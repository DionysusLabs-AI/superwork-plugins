// SuperWork 插件最小实现：只依赖 Go 标准库。
//
// 运行环境（plugin-daemon 启动插件进程时注入的环境变量）：
//
//	PLUGIN_PORT / PLUGIN_HOST   监听地址（127.0.0.1 + 随机端口）
//	PLUGIN_KEY/TITLE/DESC/VERSION  清单信息，与 plugin.yaml 对应
//	PLUGIN_UI_DIR               前端静态目录（经 /ui/ 暴露）
//	PLUGIN_TOKEN                运行时令牌：校验上下文 JWT 的 HS256 签名（aud = plugin:<key>）
//	KERNEL_SDK_URL              内核 SDK 入口（模型、文档、存储、审计等，见主仓库插件方案文档）
//	DATABASE_URL                插件自有数据库连接串（插件自己负责 schema 与迁移）
//
// 路由约定：
//
//	内核 /api/v1/plugins/<key>/api/<path>  →  daemon /rt/<key>/api/<path>  →  插件 /api/<path>
//	内核 /api/v1/plugin-ui/<key>/<file>    →  daemon /rt/<key>/ui/<file>   →  插件 /ui/<file>
//
// 业务接口必须校验 X-SuperWork-Context：内核网关用 PLUGIN_TOKEN 对调用者上下文做 HS256 JWT 签名。
package main

import (
	"crypto/hmac"
	"crypto/sha256"
	"encoding/base64"
	"encoding/json"
	"log"
	"net/http"
	"os"
	"strings"
	"time"
)

func env(k, def string) string {
	if v := strings.TrimSpace(os.Getenv(k)); v != "" {
		return v
	}
	return def
}

func writeJSON(w http.ResponseWriter, status int, v any) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(v)
}

// verifyContext 校验 X-SuperWork-Context（HS256 JWT），返回调用者上下文 claims。
// 只支持 HS256；aud 必须包含 plugin:<key>；exp 过期即拒绝。
func verifyContext(r *http.Request, key, token string) (map[string]any, bool) {
	raw := strings.TrimSpace(r.Header.Get("X-SuperWork-Context"))
	if raw == "" || token == "" {
		return nil, false
	}
	parts := strings.Split(raw, ".")
	if len(parts) != 3 {
		return nil, false
	}
	mac := hmac.New(sha256.New, []byte(token))
	mac.Write([]byte(parts[0] + "." + parts[1]))
	if !hmac.Equal([]byte(parts[2]), []byte(base64.RawURLEncoding.EncodeToString(mac.Sum(nil)))) {
		return nil, false
	}
	payload, err := base64.RawURLEncoding.DecodeString(parts[1])
	if err != nil {
		return nil, false
	}
	var claims map[string]any
	if err := json.Unmarshal(payload, &claims); err != nil {
		return nil, false
	}
	want := "plugin:" + key
	switch aud := claims["aud"].(type) {
	case string:
		if aud != want {
			return nil, false
		}
	case []any:
		ok := false
		for _, v := range aud {
			if s, _ := v.(string); s == want {
				ok = true
			}
		}
		if !ok {
			return nil, false
		}
	default:
		return nil, false
	}
	if exp, ok := claims["exp"].(float64); ok && time.Now().Unix() >= int64(exp) {
		return nil, false
	}
	if tid, _ := claims["tid"].(string); tid == "" {
		return nil, false
	}
	return claims, true
}

func main() {
	key := env("PLUGIN_KEY", "hello-plugin")
	title := env("PLUGIN_TITLE", "示例插件")
	desc := env("PLUGIN_DESC", "")
	version := env("PLUGIN_VERSION", "0.1.0")
	token := env("PLUGIN_TOKEN", "")
	uiDir := env("PLUGIN_UI_DIR", "./ui")
	host := env("PLUGIN_HOST", "127.0.0.1")
	port := env("PLUGIN_PORT", "8100")

	// 与 plugin.yaml 的 permissions 保持一致；安装时由管理员授权。
	permissions := []string{"storage"}

	mux := http.NewServeMux()

	mux.HandleFunc("GET /healthz", func(w http.ResponseWriter, r *http.Request) {
		writeJSON(w, 200, map[string]any{"ok": true, "key": key, "version": version})
	})

	// daemon 启动后拉取 /manifest 作为运行时自描述。
	mux.HandleFunc("GET /manifest", func(w http.ResponseWriter, r *http.Request) {
		writeJSON(w, 200, map[string]any{
			"key": key, "version": version, "title": title, "description": desc,
			"permissions": permissions, "ui_entry": "/index.html",
		})
	})

	mux.Handle("GET /ui/", http.StripPrefix("/ui/", http.FileServer(http.Dir(uiDir))))

	// 示例业务接口：校验上下文后回显调用者身份。把它换成你的真实逻辑。
	mux.HandleFunc("GET /api/ping", func(w http.ResponseWriter, r *http.Request) {
		claims, ok := verifyContext(r, key, token)
		if !ok {
			writeJSON(w, 401, map[string]any{"error": "E_UNAUTHENTICATED", "message": "缺少或无效的调用者上下文"})
			return
		}
		writeJSON(w, 200, map[string]any{
			"ok": true, "key": key,
			"tenant_id": claims["tid"], "user_id": claims["uid"], "role": claims["role"],
			"echo": r.URL.Query().Get("msg"),
		})
	})

	log.Printf("plugin %s v%s listening on %s:%s", key, version, host, port)
	log.Fatal(http.ListenAndServe(host+":"+port, mux))
}

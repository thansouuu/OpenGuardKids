import fs from 'node:fs'
import path from 'node:path'
import process from 'node:process'
import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// Hai chế độ chạy thử:
//   npm run dev        -> HTTP : web http://localhost:5173, API http://127.0.0.1:8000
//   npm run dev:https  -> HTTPS: web https://localhost:5173, API https://127.0.0.1:8443 (F5: TLS 1.2+)
// Chế độ HTTPS dùng chứng chỉ tự ký do `python gen_cert.py` (trong backend/) sinh ra, cùng chứng chỉ với máy chủ API.
const here = path.dirname(fileURLToPath(import.meta.url))
const certDir = process.env.OGK_CERT_DIR || path.resolve(here, '../backend/certs')

function loadCertificate() {
  try {
    return {
      cert: fs.readFileSync(path.join(certDir, 'cert.pem')),
      key: fs.readFileSync(path.join(certDir, 'key.pem')),
    }
  } catch {
    throw new Error(
      `Chưa có chứng chỉ TLS trong ${certDir}. Chạy "python gen_cert.py" trong thư mục backend/ rồi thử lại.`
    )
  }
}

export default defineConfig(({ mode }) => {
  const useHttps = mode === 'https' || process.env.OGK_HTTPS === '1'
  const apiTarget = useHttps ? 'https://127.0.0.1:8443' : 'http://127.0.0.1:8000'

  // Mặc định chỉ nghe trên chính máy này. Muốn mở bằng điện thoại cùng mạng LAN: đặt OGK_WEB_HOST=0.0.0.0 và chạy
  // `npm run dev:https`. API vẫn chỉ nghe 127.0.0.1 vì web chuyển tiếp hộ.
  const webHost = process.env.OGK_WEB_HOST || '127.0.0.1'
  if (!useHttps && !['127.0.0.1', 'localhost'].includes(webHost)) {
    console.warn('CẢNH BÁO: đang mở web ra mạng bằng HTTP, mật khẩu đi qua mạng không mã hóa. Hãy dùng npm run dev:https.')
  }

  return {
    plugins: [react(), tailwindcss()],
    server: {
      host: webHost,
      port: 5173,
      https: useHttps ? loadCertificate() : undefined,
      // Header cơ bản cho máy chủ phát triển (bản triển khai dùng frontend/public/_headers)
      headers: {
        'X-Content-Type-Options': 'nosniff',
        'Referrer-Policy': 'no-referrer',
      },
      // Chuyển tiếp API & WebSocket sang OGK-Server (FastAPI). `secure: false` chỉ để chấp nhận chứng chỉ TỰ KÝ của
      // chính máy chủ API chạy cùng máy (lab); với máy chủ thật có chứng chỉ hợp lệ thì bỏ dòng này.
      proxy: {
        '/api': {
          target: apiTarget,
          changeOrigin: true,
          secure: false,
          configure: (proxy) => {
            // HSTS từ backend không được lọt ra trình duyệt qua proxy: trình duyệt sẽ nhớ HSTS cho TÊN MIỀN `localhost`
            // và ép mọi cổng localhost khác sang HTTPS, làm hỏng chế độ `npm run dev` (HTTP).
            proxy.on('proxyRes', (proxyRes) => {
              delete proxyRes.headers['strict-transport-security']
            })
          },
        },
        '/ws': { target: apiTarget.replace(/^http/, 'ws'), ws: true, secure: false },
      },
    },
  }
})

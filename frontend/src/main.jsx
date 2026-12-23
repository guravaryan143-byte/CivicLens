import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import '@fontsource-variable/public-sans'
import '@fontsource-variable/source-serif-4'
import '@fontsource/noto-sans-devanagari/400.css'
import '@fontsource/noto-sans-devanagari/600.css'
import '@fontsource/noto-serif-devanagari/600.css'
import 'leaflet/dist/leaflet.css'
import './index.css'
import App from './App.jsx'
import { I18nProvider } from './i18n/index.jsx'
import { AuthProvider } from './lib/auth.jsx'
import { MetaProvider } from './lib/meta.jsx'

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <BrowserRouter basename={import.meta.env.BASE_URL}>
      <I18nProvider>
        <MetaProvider>
          <AuthProvider>
            <App />
          </AuthProvider>
        </MetaProvider>
      </I18nProvider>
    </BrowserRouter>
  </StrictMode>,
)

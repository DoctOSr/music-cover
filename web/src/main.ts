import { createApp } from 'vue'
import App from './App.vue'
import './styles/main.css'

// Production entry: talks to the real pywebview bridge only (window.pywebview.api).
// The browser mock lives exclusively in dev.html / dev-main.ts + mock-bridge.ts.
createApp(App).mount('#app')

import { createApp } from 'vue'
import App from './App.vue'
import './styles/main.css'

// Production entry: talks to the Electron preload bridge only (window.musicCover).
// The browser mock lives exclusively in dev.html / dev-main.ts + mock-bridge.ts.
createApp(App).mount('#app')

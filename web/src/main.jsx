import React from 'react'
import { createRoot } from 'react-dom/client'
import '@fontsource-variable/hanken-grotesk'
import './styles.css'
import App from './App.jsx'
import { apply, load } from './themes.js'

apply(load())
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => apply(load()))
createRoot(document.getElementById('root')).render(<App />)

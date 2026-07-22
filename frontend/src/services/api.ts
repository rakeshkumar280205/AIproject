import axios from 'axios'

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api/v1',
  timeout: 600000,
  headers: {
    'Content-Type': 'application/json',
  },
})

// Automatically attach JWT token to all outbound requests if present in LocalStorage
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('eka_access_token')
  if (token && config.headers) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

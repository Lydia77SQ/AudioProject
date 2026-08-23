import axios from 'axios'

const API_BASE = 'http://localhost:8003'

export async function extractInfo(text) {
  const response = await axios.post(`${API_BASE}/extract`, { text })
  return response.data
}

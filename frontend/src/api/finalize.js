import axios from 'axios'

const API_BASE = 'http://localhost:8003'

export async function finalizeMeetup({ midpoint, places, category }) {
  const response = await axios.post(`${API_BASE}/finalize`, {
    midpoint,
    places,
    category,
  })
  return response.data
}

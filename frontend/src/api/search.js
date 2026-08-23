import axios from 'axios'

const API_BASE = 'http://localhost:8003'

export async function searchPlaces({ address_a, address_b, category }) {
  const response = await axios.post(`${API_BASE}/search`, {
    address_a,
    address_b,
    category,
  })
  return response.data
}

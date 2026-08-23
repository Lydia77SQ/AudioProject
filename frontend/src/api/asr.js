import axios from 'axios'

const API_BASE = 'http://localhost:8003'

export async function recognizeAudio(audioBlob) {
  const formData = new FormData()
  formData.append('file', audioBlob, `recording_${Date.now()}.webm`)

  const response = await axios.post(`${API_BASE}/asr`, formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })

  return response.data
}

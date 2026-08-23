import { useCallback, useEffect, useState } from 'react'
import './App.css'
import { uploadAudio } from './api/upload'
import {
  formatBytes,
  formatDuration,
  useRecorder,
} from './hooks/useRecorder'

const EXAMPLE_TRANSCRIPT =
  '我在杭州东站，朋友在西湖龙翔桥地铁站，帮我们找个中间的咖啡店'

const EXAMPLE_REPLY =
  '建议在星巴克（西湖文化广场店）碰面。附近有三家咖啡店：① 星巴克（西湖文化广场店），距中点约 320 米；② 瑞幸咖啡（武林广场店），约 480 米；③ Costa（延安路店），约 650 米。'

function App() {
  const {
    isRecording,
    audioBlob,
    audioUrl,
    duration,
    fileSize,
    error,
    startRecording,
    stopRecording,
  } = useRecorder()

  const [uploading, setUploading] = useState(false)
  const [uploadedFilename, setUploadedFilename] = useState(null)
  const [uploadError, setUploadError] = useState(null)

  useEffect(() => {
    if (!audioBlob) return

    let cancelled = false
    setUploading(true)
    setUploadedFilename(null)
    setUploadError(null)

    uploadAudio(audioBlob)
      .then((data) => {
        if (!cancelled && data.success) {
          setUploadedFilename(data.filename)
        }
      })
      .catch((err) => {
        if (!cancelled) {
          const message =
            err.response?.data?.detail || err.message || '上传失败'
          setUploadError(message)
        }
      })
      .finally(() => {
        if (!cancelled) {
          setUploading(false)
        }
      })

    return () => {
      cancelled = true
    }
  }, [audioBlob])

  const handlePointerDown = useCallback(
    (event) => {
      event.preventDefault()
      startRecording()
    },
    [startRecording],
  )

  const handlePointerUp = useCallback(
    (event) => {
      event.preventDefault()
      stopRecording()
    },
    [stopRecording],
  )

  return (
    <div className="app">
      <header className="app-header">
        <h1 className="app-title">语音约碰面</h1>
        <p className="app-subtitle">说出两个人的位置和想做什么，帮你找中间的碰面地点</p>
      </header>

      <main className="app-main">
        <button
          type="button"
          className={`record-btn${isRecording ? ' recording' : ''}`}
          onPointerDown={handlePointerDown}
          onPointerUp={handlePointerUp}
          onPointerLeave={handlePointerUp}
          aria-label={isRecording ? '正在录音，松开结束' : '按住说话'}
        >
          <span className="record-btn-icon" />
          <span className="record-btn-text">
            {isRecording ? '录制中…' : '按住说话'}
          </span>
        </button>

        {error && <p className="record-error">{error}</p>}

        {audioUrl && (
          <section className="audio-preview" aria-label="本次录音预览">
            <h2 className="audio-preview-title">本次录音</h2>
            <div className="audio-meta">
              <span>时长：{formatDuration(duration)}</span>
              <span>大小：{formatBytes(fileSize)}</span>
              <span>格式：webm</span>
            </div>
            <audio className="audio-player" controls src={audioUrl}>
              您的浏览器不支持音频播放
            </audio>
          </section>
        )}

        <section className="result-panel" aria-label="识别与推荐结果">
          <h2 className="result-panel-title">识别与推荐</h2>

          <div className="result-block">
            <h3 className="result-label">上传结果</h3>
            {uploading && <p className="result-text result-text-muted">正在上传…</p>}
            {!uploading && uploadedFilename && (
              <p className="result-text">已保存至服务器：{uploadedFilename}</p>
            )}
            {!uploading && uploadError && (
              <p className="result-text result-text-error">上传失败：{uploadError}</p>
            )}
            {!uploading && !uploadedFilename && !uploadError && (
              <p className="result-text result-text-muted">录音完成后将自动上传</p>
            )}
          </div>

          <div className="result-block">
            <h3 className="result-label">你说的话</h3>
            <p className="result-text">{EXAMPLE_TRANSCRIPT}</p>
          </div>

          <div className="result-block">
            <h3 className="result-label">推荐结果</h3>
            <p className="result-text">{EXAMPLE_REPLY}</p>
          </div>

          <div className="play-row">
            <button type="button" className="play-btn" aria-label="播放语音回复">
              <span className="play-btn-icon" />
              <span>播放语音</span>
            </button>
          </div>
        </section>
      </main>
    </div>
  )
}

export default App

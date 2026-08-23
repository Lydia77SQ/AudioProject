import { useCallback, useEffect, useRef, useState } from 'react'
import './App.css'
import { recognizeAudio } from './api/asr'
import { extractInfo } from './api/extract'
import { finalizeMeetup } from './api/finalize'
import { searchPlaces } from './api/search'
import { uploadAudio } from './api/upload'
import {
  formatBytes,
  formatDuration,
  useRecorder,
} from './hooks/useRecorder'

function getErrorMessage(err, fallback) {
  const detail = err.response?.data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail.map((item) => item.msg).join('，')
  }
  return err.message || fallback
}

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

  const replyAudioRef = useRef(null)

  const [uploading, setUploading] = useState(false)
  const [uploadedFilename, setUploadedFilename] = useState(null)
  const [uploadError, setUploadError] = useState(null)
  const [recognizing, setRecognizing] = useState(false)
  const [transcript, setTranscript] = useState(null)
  const [asrError, setAsrError] = useState(null)
  const [extracting, setExtracting] = useState(false)
  const [extracted, setExtracted] = useState(null)
  const [extractError, setExtractError] = useState(null)
  const [searching, setSearching] = useState(false)
  const [searchResult, setSearchResult] = useState(null)
  const [searchError, setSearchError] = useState(null)
  const [finalizing, setFinalizing] = useState(false)
  const [replyText, setReplyText] = useState(null)
  const [replyAudioBase64, setReplyAudioBase64] = useState(null)
  const [replyAudioFormat, setReplyAudioFormat] = useState('wav')
  const [finalizeError, setFinalizeError] = useState(null)
  const [isReplyPlaying, setIsReplyPlaying] = useState(false)

  useEffect(() => {
    if (!audioBlob) return

    let cancelled = false
    setUploading(true)
    setUploadedFilename(null)
    setUploadError(null)
    setRecognizing(false)
    setTranscript(null)
    setAsrError(null)
    setExtracting(false)
    setExtracted(null)
    setExtractError(null)
    setSearching(false)
    setSearchResult(null)
    setSearchError(null)
    setFinalizing(false)
    setReplyText(null)
    setReplyAudioBase64(null)
    setReplyAudioFormat('wav')
    setFinalizeError(null)
    setIsReplyPlaying(false)

    let uploadSucceeded = false
    let asrSucceeded = false
    let extractSucceeded = false
    let searchSucceeded = false
    let extractDataCache = null

    uploadAudio(audioBlob)
      .then((uploadData) => {
        if (cancelled) return null
        if (!uploadData.success) {
          throw new Error('上传未成功')
        }
        uploadSucceeded = true
        setUploadedFilename(uploadData.filename)
        setUploading(false)
        setRecognizing(true)
        return recognizeAudio(audioBlob)
      })
      .then((asrData) => {
        if (cancelled || !asrData) return null
        asrSucceeded = true
        setTranscript(asrData.text)
        setRecognizing(false)
        setExtracting(true)
        return extractInfo(asrData.text)
      })
      .then((extractData) => {
        if (cancelled || !extractData) return null
        extractDataCache = extractData
        extractSucceeded = true
        setExtracted(extractData)
        setExtracting(false)
        setSearching(true)
        return searchPlaces(extractData)
      })
      .then((searchData) => {
        if (cancelled || !searchData) return null
        searchSucceeded = true
        setSearchResult(searchData)
        setSearching(false)
        setFinalizing(true)
        return finalizeMeetup({
          midpoint: searchData.midpoint,
          places: searchData.places,
          category: extractDataCache?.category || '',
        })
      })
      .then((finalizeData) => {
        if (cancelled || !finalizeData) return
        setReplyText(finalizeData.reply_text)
        setReplyAudioBase64(finalizeData.audio_base64)
        setReplyAudioFormat(finalizeData.audio_format || 'wav')
      })
      .catch((err) => {
        if (cancelled) return
        const message = getErrorMessage(err, '请求失败')
        if (uploadSucceeded && asrSucceeded && extractSucceeded && searchSucceeded) {
          setFinalizeError(message)
        } else if (uploadSucceeded && asrSucceeded && extractSucceeded) {
          setSearchError(message)
        } else if (uploadSucceeded && asrSucceeded) {
          setExtractError(message)
        } else if (uploadSucceeded) {
          setAsrError(message)
        } else {
          setUploadError(message)
        }
      })
      .finally(() => {
        if (!cancelled) {
          setUploading(false)
          setRecognizing(false)
          setExtracting(false)
          setSearching(false)
          setFinalizing(false)
        }
      })

    return () => {
      cancelled = true
    }
  }, [audioBlob])

  useEffect(() => {
    if (!replyAudioBase64) return

    const audio = replyAudioRef.current
    if (!audio) return

    audio.src = `data:audio/${replyAudioFormat};base64,${replyAudioBase64}`
    audio.play().catch(() => {})

    const handlePlay = () => setIsReplyPlaying(true)
    const handlePause = () => setIsReplyPlaying(false)
    const handleEnded = () => setIsReplyPlaying(false)

    audio.addEventListener('play', handlePlay)
    audio.addEventListener('pause', handlePause)
    audio.addEventListener('ended', handleEnded)

    return () => {
      audio.removeEventListener('play', handlePlay)
      audio.removeEventListener('pause', handlePause)
      audio.removeEventListener('ended', handleEnded)
    }
  }, [replyAudioBase64, replyAudioFormat])

  const handlePlayReply = useCallback(() => {
    const audio = replyAudioRef.current
    if (!audio || !replyAudioBase64) return

    if (audio.paused) {
      audio.play().catch(() => {})
    } else {
      audio.pause()
    }
  }, [replyAudioBase64])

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
            {recognizing && (
              <p className="result-text result-text-muted">正在识别语音…</p>
            )}
            {!recognizing && transcript && (
              <p className="result-text">{transcript}</p>
            )}
            {!recognizing && asrError && (
              <p className="result-text result-text-error">识别失败：{asrError}</p>
            )}
            {!recognizing && !transcript && !asrError && (
              <p className="result-text result-text-muted">
                上传成功后将自动识别你说的话
              </p>
            )}
          </div>

          <div className="result-block">
            <h3 className="result-label">提取信息</h3>
            {extracting && (
              <p className="result-text result-text-muted">正在提取地址和意图…</p>
            )}
            {!extracting && extracted && (
              <div className="extract-info">
                <p className="result-text">
                  <span className="extract-key">我的地址：</span>
                  {extracted.address_a}
                </p>
                <p className="result-text">
                  <span className="extract-key">朋友地址：</span>
                  {extracted.address_b}
                </p>
                <p className="result-text">
                  <span className="extract-key">想做什么：</span>
                  {extracted.category}
                </p>
              </div>
            )}
            {!extracting && extractError && (
              <p className="result-text result-text-error">提取失败：{extractError}</p>
            )}
            {!extracting && !extracted && !extractError && (
              <p className="result-text result-text-muted">
                识别完成后将自动提取两个地址和碰面意图
              </p>
            )}
          </div>

          <div className="result-block">
            <h3 className="result-label">推荐结果</h3>
            {searching && (
              <p className="result-text result-text-muted">正在搜索碰面地点…</p>
            )}
            {!searching && searchResult && (
              <ul className="place-list">
                {searchResult.places.map((place, index) => (
                  <li key={`${place.name}-${index}`} className="place-item">
                    <span className="place-name">{place.name}</span>
                    <span className="place-address">{place.address}</span>
                  </li>
                ))}
              </ul>
            )}
            {!searching && searchError && (
              <p className="result-text result-text-error">{searchError}</p>
            )}
            {!searching && !searchResult && !searchError && (
              <p className="result-text result-text-muted">
                提取完成后将自动搜索中间碰面地点
              </p>
            )}
            {finalizing && (
              <p className="result-text result-text-muted">正在生成语音播报…</p>
            )}
            {!finalizing && replyText && (
              <p className="result-text reply-text">{replyText}</p>
            )}
            {!finalizing && finalizeError && (
              <p className="result-text result-text-error">{finalizeError}</p>
            )}
          </div>

          <div className="play-row">
            <audio ref={replyAudioRef} className="reply-audio-hidden" />
            <button
              type="button"
              className={`play-btn${isReplyPlaying ? ' playing' : ''}`}
              onClick={handlePlayReply}
              disabled={!replyAudioBase64}
              aria-label="播放语音回复"
            >
              <span className="play-btn-icon" />
              <span>
                {finalizing
                  ? '生成中…'
                  : isReplyPlaying
                    ? '暂停播报'
                    : '播放语音'}
              </span>
            </button>
          </div>
        </section>
      </main>
    </div>
  )
}

export default App

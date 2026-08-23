import { useCallback, useEffect, useRef, useState } from 'react'

export function formatBytes(bytes) {
  if (bytes < 1024) return `${bytes} B`
  return `${(bytes / 1024).toFixed(1)} KB`
}

export function formatDuration(seconds) {
  const total = Math.round(seconds)
  const minutes = Math.floor(total / 60)
  const remainder = total % 60
  if (minutes > 0) {
    return `${minutes}:${String(remainder).padStart(2, '0')}`
  }
  return `${total} 秒`
}

function getWebmMimeType() {
  if (MediaRecorder.isTypeSupported('audio/webm;codecs=opus')) {
    return 'audio/webm;codecs=opus'
  }
  if (MediaRecorder.isTypeSupported('audio/webm')) {
    return 'audio/webm'
  }
  return ''
}

export function useRecorder() {
  const [isRecording, setIsRecording] = useState(false)
  const [audioBlob, setAudioBlob] = useState(null)
  const [audioUrl, setAudioUrl] = useState(null)
  const [duration, setDuration] = useState(null)
  const [fileSize, setFileSize] = useState(null)
  const [error, setError] = useState(null)

  const mediaRecorderRef = useRef(null)
  const streamRef = useRef(null)
  const chunksRef = useRef([])
  const startTimeRef = useRef(null)
  const urlRef = useRef(null)
  const isStartingRef = useRef(false)
  const pendingStopRef = useRef(false)

  const cleanupStream = useCallback(() => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop())
      streamRef.current = null
    }
  }, [])

  const revokeUrl = useCallback(() => {
    if (urlRef.current) {
      URL.revokeObjectURL(urlRef.current)
      urlRef.current = null
    }
  }, [])

  const startRecording = useCallback(async () => {
    if (isRecording || isStartingRef.current) return

    isStartingRef.current = true
    pendingStopRef.current = false
    setError(null)

    try {
      const mimeType = getWebmMimeType()
      if (!mimeType) {
        throw new Error('当前浏览器不支持 webm 录音格式')
      }

      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })

      if (pendingStopRef.current) {
        stream.getTracks().forEach((track) => track.stop())
        isStartingRef.current = false
        pendingStopRef.current = false
        return
      }

      revokeUrl()
      setAudioBlob(null)
      setAudioUrl(null)
      setDuration(null)
      setFileSize(null)

      streamRef.current = stream
      chunksRef.current = []

      const recorder = new MediaRecorder(stream, { mimeType })
      mediaRecorderRef.current = recorder

      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) {
          chunksRef.current.push(event.data)
        }
      }

      recorder.onstop = () => {
        const blob = new Blob(chunksRef.current, { type: mimeType })
        const url = URL.createObjectURL(blob)
        urlRef.current = url

        const elapsed = (Date.now() - startTimeRef.current) / 1000
        setAudioBlob(blob)
        setAudioUrl(url)
        setDuration(elapsed)
        setFileSize(blob.size)
        setIsRecording(false)
        cleanupStream()
      }

      startTimeRef.current = Date.now()
      recorder.start()
      setIsRecording(true)
    } catch (err) {
      setError(err.message || '无法访问麦克风，请检查权限设置')
      cleanupStream()
      setIsRecording(false)
    } finally {
      isStartingRef.current = false
    }
  }, [cleanupStream, isRecording, revokeUrl])

  const stopRecording = useCallback(() => {
    if (isStartingRef.current) {
      pendingStopRef.current = true
      return
    }

    const recorder = mediaRecorderRef.current
    if (recorder && recorder.state !== 'inactive') {
      recorder.stop()
    }
  }, [])

  useEffect(() => {
    return () => {
      revokeUrl()
      cleanupStream()
      const recorder = mediaRecorderRef.current
      if (recorder && recorder.state !== 'inactive') {
        recorder.stop()
      }
    }
  }, [cleanupStream, revokeUrl])

  return {
    isRecording,
    audioBlob,
    audioUrl,
    duration,
    fileSize,
    error,
    startRecording,
    stopRecording,
  }
}

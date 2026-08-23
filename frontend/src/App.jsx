import './App.css'

const EXAMPLE_TRANSCRIPT =
  '我在杭州东站，朋友在西湖龙翔桥地铁站，帮我们找个中间的咖啡店'

const EXAMPLE_REPLY =
  '建议在星巴克（西湖文化广场店）碰面。附近有三家咖啡店：① 星巴克（西湖文化广场店），距中点约 320 米；② 瑞幸咖啡（武林广场店），约 480 米；③ Costa（延安路店），约 650 米。'

function App() {
  const handleRecordClick = () => {
    alert('录音功能下一步实现')
  }

  return (
    <div className="app">
      <header className="app-header">
        <h1 className="app-title">语音约碰面</h1>
        <p className="app-subtitle">说出两个人的位置和想做什么，帮你找中间的碰面地点</p>
      </header>

      <main className="app-main">
        <button
          type="button"
          className="record-btn"
          onClick={handleRecordClick}
          aria-label="开始录音"
        >
          <span className="record-btn-icon" />
          <span className="record-btn-text">按住说话</span>
        </button>

        <section className="result-panel" aria-label="识别与推荐结果">
          <h2 className="result-panel-title">识别与推荐</h2>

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

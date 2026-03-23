import React, { useState, useRef } from 'react';
import { Image, Video, FileText, Upload, ArrowRight } from 'lucide-react';
import './UploadZone.css';

export default function UploadZone({ onAnalyze, isAnalyzing }) {
  const [activeTab, setActiveTab] = useState('image');
  const [file, setFile] = useState(null);
  const [textVal, setTextVal] = useState('');
  const [dragActive, setDragActive] = useState(false);
  const inputRef = useRef(null);

  const handleDrag = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === "dragenter" || e.type === "dragover") {
      setDragActive(true);
    } else if (e.type === "dragleave") {
      setDragActive(false);
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      setFile(e.dataTransfer.files[0]);
    }
  };

  const handleChange = (e) => {
    e.preventDefault();
    if (e.target.files && e.target.files[0]) {
      setFile(e.target.files[0]);
    }
  };

  const onButtonClick = () => {
    inputRef.current.click();
  };

  const triggerAnalysis = () => {
    if (activeTab === 'text') {
      if (!textVal.trim()) return;
      onAnalyze({ type: 'text', content: textVal });
    } else {
      if (!file) return;
      onAnalyze({ type: activeTab, content: file });
    }
  };

  const getAccept = () => {
    if (activeTab === 'image') return "image/*";
    if (activeTab === 'video') return "video/*";
    return "*";
  };

  return (
    <div className="upload-container glass-panel">
      
      <div className="upload-tabs">
        <button 
          className={`tab-btn ${activeTab === 'image' ? 'active' : ''}`}
          onClick={() => { setActiveTab('image'); setFile(null); }}
        >
          <Image size={16} /> Image
        </button>
        <button 
          className={`tab-btn ${activeTab === 'video' ? 'active' : ''}`}
          onClick={() => { setActiveTab('video'); setFile(null); }}
        >
          <Video size={16} /> Video
        </button>
        <button 
          className={`tab-btn ${activeTab === 'text' ? 'active' : ''}`}
          onClick={() => { setActiveTab('text'); setFile(null); }}
        >
          <FileText size={16} /> Text
        </button>
      </div>

      <div style={{ position: 'relative' }}>
        {activeTab !== 'text' ? (
          <div 
            className={`drop-zone ${dragActive ? 'drag-active' : ''}`}
            onDragEnter={handleDrag}
            onDragLeave={handleDrag}
            onDragOver={handleDrag}
            onDrop={handleDrop}
            onClick={onButtonClick}
          >
            <input 
              ref={inputRef}
              type="file" 
              accept={getAccept()} 
              style={{ display: 'none' }}
              onChange={handleChange}
            />
            {file ? (
              <>
                <Upload className="upload-icon" />
                <p className="file-name-display">{file.name}</p>
                <p className="sub-text">Click or drag to replace</p>
              </>
            ) : (
              <>
                <Upload className="upload-icon" />
                <p>
                  Drag your {activeTab} here, or <span className="highlight">browse files</span>
                </p>
                <p className="sub-text">All standard {activeTab} formats supported</p>
              </>
            )}
            
            {isAnalyzing && (
              <div className="scanning-overlay">
                <div className="scanner-line"></div>
                <div className="spinner"></div>
                <p className="scan-title">Analyzing forensically…</p>
                <p className="scan-subtitle">Processing visual artifacts & metadata</p>
              </div>
            )}
          </div>
        ) : (
          <div style={{ position: 'relative' }}>
            <textarea 
              className="text-input-area"
              placeholder="Paste the text you wish to authenticate…"
              value={textVal}
              onChange={(e) => setTextVal(e.target.value)}
              disabled={isAnalyzing}
            ></textarea>
            {isAnalyzing && (
              <div className="scanning-overlay">
                <div className="spinner"></div>
                <p className="scan-title">Running NLP analysis…</p>
                <p className="scan-subtitle">Evaluating linguistic patterns</p>
              </div>
            )}
          </div>
        )}
      </div>

      <button 
        className="analyze-btn" 
        onClick={triggerAnalysis}
        disabled={isAnalyzing || (activeTab === 'text' ? !textVal.trim() : !file)}
      >
        {isAnalyzing ? 'Analyzing…' : 'Begin Analysis'}
        <ArrowRight size={16} />
      </button>

    </div>
  );
}

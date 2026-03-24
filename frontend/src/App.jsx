import { useState } from 'react';
import './App.css';
import UploadZone from './components/UploadZone';
import ResultsView from './components/ResultsView';
import LandingPage from './components/LandingPage';

function App() {
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  const handleAnalyze = async (data) => {
    setIsAnalyzing(true);
    setResult(null);
    setError(null);
    
    try {
      let endpoint = '';
      let bodyData = null;

      if (data.type === 'text') {
        endpoint = '/api/analyze/text';
        const formData = new FormData();
        formData.append('text', data.content);
        bodyData = formData;
      } else {
        endpoint = `/api/analyze/${data.type}`;
        const formData = new FormData();
        formData.append('file', data.content);
        bodyData = formData;
      }

      const response = await fetch(endpoint, {
        method: 'POST',
        body: bodyData,
      });

      if (!response.ok) {
        throw new Error('Analysis failed.');
      }

      const resData = await response.json();
      setResult(resData.results);
      
      setTimeout(() => {
        window.scrollTo({ top: document.body.scrollHeight, behavior: 'smooth' });
      }, 100);

    } catch (err) {
      console.error(err);
      setError('Unable to connect to the analysis engine. Please ensure the backend server is running.');
    } finally {
      setIsAnalyzing(false);
    }
  };

  return (
    <>
      {/* Cinematic Landing Hero */}
      <LandingPage />

    <div className="app-container" id="analysis-section">
      
      {/* Navigation */}
      <nav className="nav-bar">
        <div className="nav-brand">
          <div className="nav-logo">
            <svg xmlns="http://www.w3.org/2000/svg" width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
              <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10"/>
              <path d="m9 12 2 2 4-4"/>
            </svg>
          </div>
          <span className="nav-title">DeepShield</span>
        </div>
        <span className="nav-tagline">Forensic Intelligence</span>
      </nav>

      {/* Hero */}
      <section className="hero-section">
        <p className="hero-overline">Multi-Modal Analysis Engine</p>
        <h1 className="hero-title">
          Authenticate <em>Truth</em>
        </h1>
        <p className="hero-description">
          Advanced forensic intelligence for detecting synthetic media across images, 
          video, and text — powered by error level analysis, computer vision, and 
          natural language processing.
        </p>
      </section>

      <div className="gold-line-wide" style={{ margin: '0 3rem' }}></div>

      {/* Main */}
      <main className={`main-content ${result && !isAnalyzing ? 'has-results' : ''}`}>
        <UploadZone onAnalyze={handleAnalyze} isAnalyzing={isAnalyzing} />
        {result && !isAnalyzing && (
          <ResultsView result={result} />
        )}
      </main>

      {error && (
        <div className="error-banner">
          {error}
        </div>
      )}

      {/* Footer */}
      <footer className="footer">
        <p>DeepShield — Forensic Authenticity Verification</p>
      </footer>

    </div>
    </>
  );
}

export default App;

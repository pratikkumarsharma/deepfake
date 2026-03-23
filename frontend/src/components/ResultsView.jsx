import React from 'react';
import { AlertTriangle, CheckCircle, Info, ShieldAlert, XCircle, Eye, Database, FileText, Shield } from 'lucide-react';
import './ResultsView.css';

const STATUS_ICONS = {
  pass: { Icon: CheckCircle, cls: 'pass' },
  fail: { Icon: XCircle, cls: 'fail' },
  warning: { Icon: AlertTriangle, cls: 'warning' },
  info: { Icon: Info, cls: 'info' },
};

function CheckItem({ check }) {
  const { Icon, cls } = STATUS_ICONS[check.status] || STATUS_ICONS.info;
  return (
    <div className={`check-item status-${check.status}`}>
      <Icon size={16} className={`check-icon ${cls}`} />
      <div className="check-content">
        <div className="check-name">{check.check}</div>
        <div className="check-detail">{check.detail}</div>
      </div>
    </div>
  );
}

export default function ResultsView({ result }) {
  if (!result) return null;

  const { score, verdict, checks, ela_image_url, metadata, stats } = result;

  let scoreColor = "var(--green-pass)";
  let verdictClass = "success";
  let VerdictIcon = Shield;

  if (score > 50) {
    scoreColor = "var(--red-alert)";
    verdictClass = "danger";
    VerdictIcon = AlertTriangle;
  } else if (score > 25) {
    scoreColor = "var(--amber-warn)";
    verdictClass = "warning";
    VerdictIcon = ShieldAlert;
  }

  const scoreDeg = `${(score / 100) * 360}deg`;

  const passCount = checks ? checks.filter(c => c.status === 'pass').length : 0;
  const failCount = checks ? checks.filter(c => c.status === 'fail').length : 0;
  const warnCount = checks ? checks.filter(c => c.status === 'warning').length : 0;

  return (
    <div className="results-container glass-panel results-active">
      
      {/* Score */}
      <div className="score-header">
        <div className="score-circle" style={{ '--score-color': scoreColor, '--score-deg': scoreDeg }}>
          <div className="score-content">
            <span className="score-value">{score}</span>
            <span className="score-label">Risk Score</span>
          </div>
        </div>
        <div className="verdict-row">
          <VerdictIcon size={24} className={`verdict ${verdictClass}`} />
          <h2 className={`verdict ${verdictClass}`}>{verdict}</h2>
        </div>
        <p className="checks-summary">
          {passCount} passed · {failCount} failed · {warnCount} warnings
        </p>
      </div>

      <div className="section-divider"></div>

      {/* ELA Image */}
      {ela_image_url && (
        <div className="ela-section">
          <div className="section-header">
            <Eye size={14} /> Error Level Analysis
          </div>
          <div className="ela-image-container">
            <img src={`http://localhost:8000${ela_image_url}`} alt="ELA" />
            <div className="ela-caption">
              Bright regions indicate higher error levels — potential manipulation
            </div>
          </div>
        </div>
      )}

      {/* Text Stats */}
      {stats && (
        <>
          <div className="section-divider"></div>
          <div>
            <div className="section-header">
              <FileText size={14} /> Text Statistics
            </div>
            <div className="text-stats">
              <div className="stat-card">
                <div className="stat-value">{stats.word_count}</div>
                <div className="stat-label">Words</div>
              </div>
              <div className="stat-card">
                <div className="stat-value">{stats.sentence_count}</div>
                <div className="stat-label">Sentences</div>
              </div>
              <div className="stat-card">
                <div className="stat-value">{stats.unique_words}</div>
                <div className="stat-label">Unique</div>
              </div>
            </div>
          </div>
        </>
      )}

      <div className="section-divider"></div>

      {/* Forensic Checks */}
      {checks && checks.length > 0 && (
        <div className="checks-section">
          <div className="section-header">
            <Database size={14} /> Forensic Analysis — {checks.length} checks
          </div>
          {checks.map((check, idx) => (
            <CheckItem key={idx} check={check} />
          ))}
        </div>
      )}

      {/* Metadata */}
      {metadata && Object.keys(metadata).length > 0 && (
        <>
          <div className="section-divider"></div>
          <div className="metadata-section">
            <div className="section-header">
              <Database size={14} /> EXIF Metadata — {Object.keys(metadata).length} tags
            </div>
            <div className="metadata-grid">
              {Object.entries(metadata).slice(0, 12).map(([key, value]) => (
                <div className="meta-tag" key={key}>
                  <span className="meta-key">{key}</span>
                  <span className="meta-value">{value}</span>
                </div>
              ))}
            </div>
          </div>
        </>
      )}

    </div>
  );
}

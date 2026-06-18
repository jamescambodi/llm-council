import { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import './Stage1.css';

export default function Stage1({ responses }) {
  const [activeTab, setActiveTab] = useState(0);

  if (!responses || responses.length === 0) {
    return null;
  }

  const active = responses[activeTab];

  return (
    <div className="stage stage1">
      <h3 className="stage-title">Stage 1: Individual Responses</h3>

      <div className="tabs">
        {responses.map((resp, index) => (
          <button
            key={index}
            className={`tab ${activeTab === index ? 'active' : ''} ${resp.error ? 'error' : ''}`}
            onClick={() => setActiveTab(index)}
            title={resp.error ? (resp.error_message || 'No response') : resp.model}
          >
            {resp.model.split('/')[1] || resp.model}
            {resp.error && <span className="error-badge">✕</span>}
          </button>
        ))}
      </div>

      <div className="tab-content">
        <div className="model-name">{active.model}</div>
        {active.error ? (
          <div className="error-content">
            <span className="error-icon">⚠</span>
            <span>{active.error_message || 'Model did not respond.'}</span>
          </div>
        ) : (
          <div className="response-text markdown-content">
            <ReactMarkdown remarkPlugins={[remarkGfm]}>{active.response}</ReactMarkdown>
          </div>
        )}
      </div>
    </div>
  );
}

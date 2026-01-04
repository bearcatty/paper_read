import React, { useState, useEffect } from 'react';
import axios from 'axios';

const SettingsView = ({ onBack }) => {
  const [activeTab, setActiveTab] = useState('models');
  const [modelConfig, setModelConfig] = useState({
    default_model: 'gpt-oss-20b'
  });
  const [availableModels, setAvailableModels] = useState([]);
  const [isLoadingModels, setIsLoadingModels] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [saveStatus, setSaveStatus] = useState(null);

  const fetchSettings = async () => {
    try {
      const res = await axios.get('/api/settings/default_model');
      if (res.data.value) {
        setModelConfig({ default_model: res.data.value });
      }
    } catch (err) {
      console.error('Failed to fetch settings:', err);
    }
  };

  const fetchModels = async () => {
    setIsLoadingModels(true);
    try {
      const res = await axios.get('/api/models');
      if (res.data && res.data.data) {
        // Sort: loaded models first
        const sortedModels = res.data.data.sort((a, b) => {
          if (a.state === 'loaded' && b.state !== 'loaded') return -1;
          if (a.state !== 'loaded' && b.state === 'loaded') return 1;
          return 0;
        });
        setAvailableModels(sortedModels);
      } else {
        setAvailableModels([]);
      }
    } catch (err) {
      console.error('Failed to fetch models from LM Studio:', err);
      setAvailableModels([]);
    } finally {
      setIsLoadingModels(false);
    }
  };

  useEffect(() => {
    fetchSettings();
    fetchModels();
  }, []);

  const handleSave = async () => {
    setIsSaving(true);
    setSaveStatus(null);
    try {
      await axios.post('/api/settings', modelConfig);
      setSaveStatus({ type: 'success', message: 'Settings saved successfully!' });
      setTimeout(() => setSaveStatus(null), 3000);
    } catch (err) {
      setSaveStatus({ type: 'error', message: 'Failed to save settings.' });
    } finally {
      setIsSaving(false);
    }
  };

  const selectedModelData = availableModels.find(m => m.id === modelConfig.default_model);
  const isSelectedModelActive = selectedModelData?.state === 'loaded';

  return (
    <div className="settings-container fade-in">
      <header className="settings-header">
        <button className="back-btn" onClick={onBack}>
          <span className="back-icon">←</span> Back to Library
        </button>
        <h1>Management & Settings</h1>
      </header>

      <div className="settings-layout">
        <aside className="settings-sidebar">
          <nav>
            <button 
              className={`settings-nav-item ${activeTab === 'models' ? 'active' : ''}`}
              onClick={() => setActiveTab('models')}
            >
              <span className="icon">🤖</span> AI Models
            </button>
            <button 
              className={`settings-nav-item ${activeTab === 'account' ? 'active' : ''}`}
              onClick={() => setActiveTab('account')}
            >
              <span className="icon">👤</span> Account
            </button>
            <button 
              className={`settings-nav-item ${activeTab === 'appearance' ? 'active' : ''}`}
              onClick={() => setActiveTab('appearance')}
            >
              <span className="icon">🎨</span> Appearance
            </button>
          </nav>
        </aside>

        <main className="settings-content">
          {activeTab === 'models' && (
            <div className="settings-section">
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
                <div>
                  <h2 style={{ margin: 0 }}>AI Model Configuration</h2>
                  <p className="text-muted">Select and verify the Large Language Model state.</p>
                </div>
                <button 
                  className="manage-btn" 
                  onClick={fetchModels}
                  disabled={isLoadingModels}
                >
                  {isLoadingModels ? 'Refreshing...' : '🔄 Refresh Status'}
                </button>
              </div>
              
              <div className="form-group">
                <label>Select Active Model</label>
                <div className="input-with-hint">
                  {availableModels.length > 0 ? (
                    <select 
                      value={modelConfig.default_model}
                      onChange={(e) => setModelConfig({ ...modelConfig, default_model: e.target.value })}
                      className="settings-select"
                    >
                      <option value="" disabled>-- Select a model --</option>
                      {availableModels.map(model => (
                        <option key={model.id} value={model.id}>
                          {model.state === 'loaded' ? '🟢 [Active] ' : '⭕ [Idle] '} {model.id}
                        </option>
                      ))}
                      {/* Allow custom if not in list */}
                      {!availableModels.some(m => m.id === modelConfig.default_model) && modelConfig.default_model && (
                         <option value={modelConfig.default_model}>⚠️ [Custom] {modelConfig.default_model}</option>
                      )}
                    </select>
                  ) : (
                    <div style={{ display: 'flex', gap: '10px', flexDirection: 'column' }}>
                       <input 
                        type="text" 
                        value={modelConfig.default_model}
                        onChange={(e) => setModelConfig({ ...modelConfig, default_model: e.target.value })}
                        placeholder="No active models found. Enter name manually..."
                      />
                      {isLoadingModels === false && <p style={{ color: '#ff6b6b', fontSize: '0.85rem', margin: 0 }}>⚠️ No models detected from LM Studio. Make sure it is running and a model is loaded.</p>}
                    </div>
                  )}
                  <small>Models marked with 🟢 are currently loaded in RAM/VRAM.</small>
                </div>
              </div>

              <div className={`model-status-card ${isSelectedModelActive ? 'active' : 'warning'}`}>
                <div className="status-header">
                  <span className={`status-dot ${isSelectedModelActive ? 'active' : (selectedModelData ? 'inactive' : 'error')}`}></span>
                  <strong>
                    Current Status: {isSelectedModelActive ? 'Active & Ready' : (selectedModelData ? 'Not Loaded (Selected)' : 'Model Not Found')}
                  </strong>
                </div>
                {selectedModelData && !isSelectedModelActive && (
                  <p style={{ color: '#f59e0b', fontSize: '0.9rem', marginTop: '0.5rem' }}>
                    Note: The selected model is downloaded but not currently loaded into memory in LM Studio.
                  </p>
                )}
                {!selectedModelData && modelConfig.default_model && (
                   <p style={{ color: '#ef4444', fontSize: '0.9rem', marginTop: '0.5rem' }}>
                    Warning: The configured model is not detected in your local LM Studio library.
                  </p>
                )}
              </div>

              <div className="settings-actions">
                <button 
                  className="btn-primary" 
                  onClick={handleSave}
                  disabled={isSaving}
                >
                  {isSaving ? 'Saving...' : 'Save Changes'}
                </button>
              </div>
            </div>
          )}

          {activeTab === 'account' && (
            <div className="settings-section empty-state">
              <div className="empty-icon">👤</div>
              <h2>User Management</h2>
              <p>Profile and account management features are coming soon.</p>
            </div>
          )}

          {activeTab === 'appearance' && (
            <div className="settings-section empty-state">
              <div className="empty-icon">🎨</div>
              <h2>Appearance Settings</h2>
              <p>Custom themes and layout options are coming soon.</p>
            </div>
          )}

          {saveStatus && (
            <div className={`status-toast ${saveStatus.type}`}>
              {saveStatus.message}
            </div>
          )}
        </main>
      </div>
    </div>
  );
};

export default SettingsView;

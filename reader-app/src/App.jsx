import React, { useState, useEffect, useLayoutEffect, useRef } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkMath from 'remark-math';
import remarkGfm from 'remark-gfm';
import rehypeKatex from 'rehype-katex';
import 'katex/dist/katex.min.css';
import './index.css';
import axios from 'axios';
import SettingsView from './SettingsView';

const Citation = React.memo(({ id, content }) => {
  return (
    <span className="citation-marker">
      [{id}]
      <div className="citation-tooltip">
        <div style={{ fontWeight: '600', color: 'var(--accent-blue)', marginBottom: '4px' }}>Reference [{id}]</div>
        <div className="ref-content">{content || 'Reference detail not found.'}</div>
      </div>
    </span>
  );
});

const ChunkPair = React.memo(({ 
  chunk, translation, importance, communityImpact, paperId, onRate,
  isHovered, onMouseEnter, onMouseLeave, onMouseUp, 
  sectionAnnots, assets, references, onDeleteAnnotation, onImageClick,
  activeAnnotationId, setActiveAnnotationId, setIsActionPanelOpen,
  readingMode
}) => {
  const impLevel = importance || 1;
  const importanceClass = `importance-level-${impLevel}`;
  const isAssetChunk = /^\[\[(?:IMAGE|TABLE):\d+\]\]$/.test(chunk.text?.trim() || "");

  const renderCitations = (content) => {
    if (typeof content !== 'string') {
      if (Array.isArray(content)) {
        return content.map((child, i) => (
          <React.Fragment key={i}>{renderCitations(child)}</React.Fragment>
        ));
      }
      return content;
    }
    const text = content;
    const subParts = text.split(/(\[\d+(?:,\s*\d+)*\])/g);
    return subParts.map((subPart, j) => {
      const match = subPart.match(/\[(\d+(?:,\s*\d+)*)\]/);
      if (match) {
        const ids = match[1].split(/,\s*/);
        return ids.map((id, idx) => {
          const ref = references?.find(r => r.ref_key === id);
          return (
            <React.Fragment key={`cit-${j}-${idx}`}>
              <Citation id={id} content={ref?.content} />
              {idx < ids.length - 1 ? ', ' : ''}
            </React.Fragment>
          );
        });
      }
      return subPart;
    });
  };

  const renderMarkdown = (content, annots) => {
    if (!content) return null;

    // 1. Preprocess: remove translation artifacts and inject markers
    let processedContent = content.replace(/\[\[VAL:.*?\]\]/g, '');
    const activeAnnotsForChunk = [];
    
    if (annots && annots.length > 0) {
      annots.forEach(annot => {
        const chars = annot.text.split('');
        const fuzzyPattern = chars.map(c => {
          if (/\s/.test(c)) return '[\\s\\W\\_]+';
          const escaped = c.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
          return escaped + '[\\*\\_~`]*';
        }).join('');

        try {
          const regex = new RegExp(`(${fuzzyPattern})`, 'gi');
          processedContent = processedContent.replace(regex, (match) => {
            return `§§START:${annot.id}§§${match}§§END:${annot.id}§§`;
          });
          activeAnnotsForChunk.push(annot);
        } catch (e) {}
      });
    }

    // 2. Custom rehype plugin to handle markers across nodes
    const rehypeAnnotate = () => (tree) => {
      let currentAnnotId = null;
      let lastMarkNode = null;
      const walk = (node) => {
        if (!node.children) return;
        const newChildren = [];
        node.children.forEach(child => {
          if (child.type === 'text') {
            const pieces = child.value.split(/(§§(?:START|END):[a-f0-9]+§§)/g);
            pieces.forEach((piece, i) => {
              const startMatch = piece.match(/§§START:([a-f0-9]+)§§/);
              const endMatch = piece.match(/§§END:([a-f0-9]+)§§/);
              if (startMatch) {
                currentAnnotId = startMatch[1];
              } else if (endMatch) {
                if (lastMarkNode) {
                  lastMarkNode.properties['data-is-last'] = 'true';
                }
                currentAnnotId = null;
              } else if (piece) {
                if (currentAnnotId) {
                  const markNode = {
                    type: 'element',
                    tagName: 'mark',
                    properties: { 'data-annot-id': currentAnnotId },
                    children: [{ type: 'text', value: piece }]
                  };
                  newChildren.push(markNode);
                  lastMarkNode = markNode;
                } else {
                  newChildren.push({ type: 'text', value: piece });
                }
              }
            });
          } else {
            newChildren.push(child);
            walk(child);
          }
        });
        node.children = newChildren;
      };
      walk(tree);
    };

    const assetSegments = processedContent.split(/(\[\[(?:IMAGE|TABLE):\d+\]\])/g);
    
    return assetSegments.map((segment, segmentIdx) => {
      const assetMatch = segment.match(/\[\[(IMAGE|TABLE):(\d+)\]\]/);
      if (assetMatch) {
         const type = assetMatch[1].toLowerCase();
         const index = parseInt(assetMatch[2]);
         const asset = assets?.[index];
         if (!asset) return null;
         return (
           <div key={`asset-${segmentIdx}`} className="inline-asset">
             {type === 'image' && (
               <div className="asset-image">
                 <img 
                  src={asset.content.startsWith('api/') || asset.content.startsWith('/api/') ? (asset.content.startsWith('/') ? asset.content : '/' + asset.content) : `/api/${asset.content}`} 
                  alt="Figure" 
                  onClick={() => onImageClick(asset.content.startsWith('api/') || asset.content.startsWith('/api/') ? (asset.content.startsWith('/') ? asset.content : '/' + asset.content) : `/api/${asset.content}`)} 
                  style={{ cursor: 'zoom-in' }} 
                />
                 <p className="asset-caption">Figure {index + 1}</p>
               </div>
             )}
             {type === 'table' && (
                <div className="asset-table-wrapper">
                  <div className="asset-table-header">Table {index + 1}</div>
                  <div className="asset-table">
                    <ReactMarkdown 
                      remarkPlugins={[remarkMath, remarkGfm]} 
                      rehypePlugins={[[rehypeKatex, { strict: false, throwOnError: false }]]}
                    >
                      {asset.content}
                    </ReactMarkdown>
                  </div>
                </div>
              )}
           </div>
         );
      }

      return (
        <ReactMarkdown 
          key={`md-${segmentIdx}`}
          remarkPlugins={[remarkMath, remarkGfm]} 
          rehypePlugins={[rehypeAnnotate, [rehypeKatex, { strict: false, throwOnError: false }]]}
          components={{
            mark: ({ node, ...props }) => {
              const annotId = node.properties?.['data-annot-id'];
              const isLast = node.properties?.['data-is-last'] === 'true';
              const annot = activeAnnotsForChunk.find(a => a.id === annotId);
              const isActive = activeAnnotationId === annotId;

              return (
                <mark 
                  className={`annotation-mark ${isActive ? 'active' : ''}`} 
                  data-annot-id={annotId}
                  style={{ backgroundColor: annot?.color || '#ffeb3b', cursor: 'pointer' }}
                  onClick={(e) => {
                    e.stopPropagation();
                    if (annotId) {
                      setActiveAnnotationId(annotId);
                      setIsActionPanelOpen(true);
                      // Scroll to sidebar card (handled by useLayoutEffect or similar if needed)
                      setTimeout(() => {
                        const card = document.getElementById(`annot-card-${annotId}`);
                        card?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
                      }, 100);
                    }
                  }}
                >
                  <span className="annot-text-wrapper">{renderCitations(props.children)}</span>
                </mark>
              );
            },
            text: ({ children }) => renderCitations(children)
          }}
        >
          {segment}
        </ReactMarkdown>
      );
    });
  };

  if (isAssetChunk) {
    return (
      <div className="asset-chunk-row">
        {renderMarkdown(chunk.text, sectionAnnots)}
      </div>
    );
  }

  const avgScore = communityImpact?.avg || 0;
  const isHighValue = avgScore > 2.0;

  return (
    <div 
      className={`chunk-pair ${importanceClass} ${isHighValue ? 'community-high-value' : ''} ${isHovered ? 'highlighted' : ''} ${readingMode === 'bilingual' ? 'bilingual-mode' : `reading-${readingMode}`}`}
      onMouseEnter={onMouseEnter}
      onMouseLeave={onMouseLeave}
      onMouseUp={onMouseUp}
    >
      {isHighValue && (
        <div className="community-badge" title={`Community High-Value (Avg: ${avgScore.toFixed(1)})`}>
          🔥
        </div>
      )}
      
      {isHovered && (
        <div className="community-rating-bar">
          <span className="community-score" title="Community Consensus Score">
            {avgScore > 0 ? `⭐ ${avgScore.toFixed(1)} (${communityImpact.count})` : 'Unrated'}
          </span>
          <div className="rate-btns">
            <button className="rate-btn r1" onClick={() => onRate(1)} title="Low Relevance">L</button>
            <button className="rate-btn r2" onClick={() => onRate(2)} title="Medium Relevance">M</button>
            <button className="rate-btn r3" onClick={() => onRate(3)} title="High Relevance (Essential)">H</button>
          </div>
        </div>
      )}
      <div className="chunk-block chunk-en">
        {renderMarkdown(chunk.text, sectionAnnots)}
      </div>
      <div className={`chunk-block chunk-zh ${!translation ? 'pending' : ''}`}>
        {renderMarkdown(translation || 'Waiting for translation...', sectionAnnots)}
      </div>
    </div>
  );
});

function App() {
  const [library, setLibrary] = useState([]);
  const [currentPaper, setCurrentPaper] = useState(null);
  const [activeTab, setActiveTab] = useState('Abstract');
  const [isChatOpen, setIsChatOpen] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [isDragging, setIsDragging] = useState(false);
  const [uploadStatus, setUploadStatus] = useState('');
  const [chatMessages, setChatMessages] = useState([]);
  const [userInput, setUserInput] = useState('');
  const [isTyping, setIsTyping] = useState(false);
  const [activeTranslations, setActiveTranslations] = useState(new Set());
  const [translations, setTranslations] = useState({});
  const [loading, setLoading] = useState(true);
  const [hoveredChunk, setHoveredChunk] = useState(null); // { sectionId, index }
  const [translationErrors, setTranslationErrors] = useState({});
  const [paperLoadError, setPaperLoadError] = useState(null);
  const [importanceHeatmap, setImportanceHeatmap] = useState({}); // { sectionIdOrHash: { avg, count } }
  const [showHighValueOnly, setShowHighValueOnly] = useState(false);
  const [paperToDelete, setPaperToDelete] = useState(null);
  const [showSettings, setShowSettings] = useState(false);
  const [isUploadCollapsed, setIsUploadCollapsed] = useState(true);
  const [configuredModel, setConfiguredModel] = useState('gpt-oss-20b');
  const [arxivUrl, setArXivUrl] = useState('');

  // Sidebar and Annotation UI States
  const [activeAnnotationId, setActiveAnnotationId] = useState(null);
  const [isIngestingArXiv, setIsIngestingArXiv] = useState(false);
  const [searchResults, setSearchResults] = useState([]);
  const [isSearchingArXiv, setIsSearchingArXiv] = useState(false);
  const [selectedSearchPapers, setSelectedSearchPapers] = useState(new Set());
  const [batchIngestStatus, setBatchIngestStatus] = useState({});
  const [selectedImage, setSelectedImage] = useState(null);
  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
  const [isFocusMode, setIsFocusMode] = useState(false);
  const [importances, setImportances] = useState({}); // Tracking { [chunkId]: level }
  const [translationTasks, setTranslationTasks] = useState({}); // Tracking { [sectionId]: { status, current, total } }
  const [isTranslatingAll, setIsTranslatingAll] = useState(false);
  const [overallProgress, setOverallProgress] = useState(0); // 0 to 100
  const [annotations, setAnnotations] = useState([]);
  const [collections, setCollections] = useState([]);
  const [selectedCollectionId, setSelectedCollectionId] = useState(null); // null means All Papers
  const [showNewCollectionModal, setShowNewCollectionModal] = useState(false);
  const [newCollectionName, setNewCollectionName] = useState('');
  const [useNativeHtml, setUseNativeHtml] = useState(true);
  const [activeView, setActiveView] = useState('paper'); // 'paper' or 'overview'
  const [readingMode, setReadingMode] = useState('source'); // 'source', 'translation', 'bilingual'
  const [isActionPanelOpen, setIsActionPanelOpen] = useState(true);
  const [collectionToDelete, setCollectionToDelete] = useState(null);
  const [tags, setTags] = useState([]);
  const [selectedTagId, setSelectedTagId] = useState(null);
  const [toast, setToast] = useState({ message: '', type: null });
  const [totalPaperCount, setTotalPaperCount] = useState(0);
  const [newTagName, setNewTagName] = useState('');
  const [tagToDelete, setTagToDelete] = useState(null);
  const [showNewTagModal, setShowNewTagModal] = useState(false);
  const [activityToDelete, setActivityToDelete] = useState(null);
  const [recentPapers, setRecentPapers] = useState([]);
  const [newestPapers, setNewestPapers] = useState([]);
  const [users, setUsers] = useState([]);
  const [currentUser, setCurrentUser] = useState(null);
  const [subscriptions, setSubscriptions] = useState([]);
  const [activityFeed, setActivityFeed] = useState([]);
  const [showProfileModal, setShowProfileModal] = useState(false);
  const [newUserName, setNewUserName] = useState('');
  const [selection, setSelection] = useState(null); // { text, paper_id, section_id, range, rect }
  const [annotationComment, setAnnotationComment] = useState('');
  const [annotationColor, setAnnotationColor] = useState('#ffeb3b');
  const [deepSummary, setDeepSummary] = useState(null);
  const [isGeneratingSummary, setIsGeneratingSummary] = useState(false);
  const [showSummaryModal, setShowSummaryModal] = useState(false);
  const eventSources = useRef({});
  const readerRef = useRef(null);
  const chatEndRef = useRef(null);

  useEffect(() => {
    const handleKeyDown = (e) => {
      if (e.key === 'Escape' && isFocusMode) {
        setIsFocusMode(false);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isFocusMode]);

  useEffect(() => {
    // Set up axios interceptor for user scoping
    const interceptor = axios.interceptors.request.use(config => {
      const activeUser = JSON.parse(localStorage.getItem('currentUser') || '{"id": "default-user"}');
      config.headers['X-User-Id'] = activeUser.id;
      return config;
    });
    
    fetchUsers();
    
    return () => axios.interceptors.request.eject(interceptor);
  }, []);

  useEffect(() => {
    if (currentUser) {
      const initDashboard = async () => {
        await fetchPapers();
        await fetchCollections();
        await fetchTags();
        await fetchDashboardData();
        await fetchActivityFeed();
        await fetchSubscriptions();
        syncAllSubscriptions();
      };
      initDashboard();
    }
  }, [currentUser]);

  useEffect(() => {
    fetchConfiguredModel();
  }, []);

  // MathJax integration for Native View
  useEffect(() => {
    if (useNativeHtml && activeView === 'paper' && currentPaper?.source_html) {
      if (!window.MathJax) {
        window.MathJax = {
          tex: {
            inlineMath: [['$', '$'], ['\\(', '\\)']],
            displayMath: [['$$', '$$'], ['\\[', '\\]']],
            processEscapes: true
          },
          options: {
            ignoreHtmlClass: 'tex2jax_ignore',
            processHtmlClass: 'tex2jax_process'
          },
          startup: {
            typeset: false // We will handle typesetting manually
          }
        };
        const script = document.createElement('script');
        script.id = 'mathjax-script';
        script.src = "https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js";
        script.async = true;
        document.head.appendChild(script);
        
        script.onload = () => {
          setTimeout(() => {
            if (window.MathJax?.typesetPromise) {
              window.MathJax.typesetPromise(['.native-html-content']).catch(err => console.warn('MathJax initial typeset failed:', err));
            }
          }, 300);
        };
      } else {
        // Already loaded, just typeset the new content
        setTimeout(() => {
          if (window.MathJax?.typesetPromise) {
            window.MathJax.typesetPromise(['.native-html-content']).catch(err => console.warn('MathJax update typeset failed:', err));
          }
        }, 300);
      }
    }
  }, [useNativeHtml, activeView, currentPaper?.source_html]);

  const fetchDashboardData = async () => {
    try {
      const [recentResp, newestResp] = await Promise.all([
        axios.get('/api/papers/recent'),
        axios.get('/api/papers/new')
      ]);
      setRecentPapers(recentResp.data);
      setNewestPapers(newestResp.data);
    } catch (err) {
      console.error('Failed to fetch dashboard data:', err);
    }
  };

  const fetchActivityFeed = async () => {
    try {
      const resp = await axios.get('/api/activity/feed');
      setActivityFeed(resp.data);
    } catch (err) {
      console.error('Failed to fetch activity feed:', err);
    }
  };

  const handleDeleteActivity = (e, item) => {
    if (e) {
      e.stopPropagation();
      e.preventDefault();
      if (e.nativeEvent && e.nativeEvent.stopImmediatePropagation) {
        e.nativeEvent.stopImmediatePropagation();
      }
    }
    setActivityToDelete(item);
  };

  const confirmUndoActivity = async () => {
    if (!activityToDelete) return;
    
    try {
      if (activityToDelete.activity_type === 'annotation') {
        const annotId = String(activityToDelete.event_id).replace('annot_', '');
        await axios.delete(`/api/annotations/${annotId}`);
      } else if (activityToDelete.activity_type === 'tag_assignment') {
        await axios.delete(`/api/papers/${activityToDelete.paper_id}/tags/${activityToDelete.entity_id}`);
      } else if (activityToDelete.activity_type === 'collection_addition') {
        await axios.delete(`/api/collections/${activityToDelete.entity_id}/papers/${activityToDelete.paper_id}`);
      }
      
      showToast('Activity undone!');
      fetchActivityFeed();
      fetchCollections();
      fetchTags();
      fetchDashboardData();
      setActivityToDelete(null);
    } catch (err) {
      console.error('Failed to delete activity:', err);
      showToast('Failed to undo activity', 'error');
    }
  };

  const handleGenerateDeepSummary = async (isRegenerate = false) => {
    if (!currentPaper) return;
    setIsGeneratingSummary(true);
    setShowSummaryModal(true);
    try {
      const resp = await axios.post(`/api/papers/${currentPaper.id}/deep-summary${isRegenerate ? '?force=true' : ''}`);
      setDeepSummary(resp.data);
      showToast(isRegenerate ? 'Summary regenerated!' : 'Deep summary generated!');
    } catch (err) {
      console.error('Failed to generate summary:', err);
      showToast('Failed to generate deep summary', 'error');
    } finally {
      setIsGeneratingSummary(false);
    }
  };

  const handleViewDeepSummary = () => {
    if (deepSummary) {
      setShowSummaryModal(true);
    } else {
      handleGenerateDeepSummary();
    }
  };

  const fetchDeepSummary = async (paperId) => {
    try {
      const resp = await axios.get(`/api/papers/${paperId}/deep-summary`);
      setDeepSummary(resp.data);
    } catch (err) {
      // 404 is expected if not-yet-generated
      setDeepSummary(null);
    }
  };

  const fetchUsers = async () => {
    try {
      const resp = await axios.get('/api/users');
      setUsers(resp.data);
      
      const savedUser = localStorage.getItem('currentUser');
      if (savedUser) {
        setCurrentUser(JSON.parse(savedUser));
      } else {
        const defaultUser = resp.data.find(u => u.id === 'default-user') || resp.data[0];
        if (defaultUser) {
          handleSwitchUser(defaultUser);
        }
      }
    } catch (err) {
      console.error('Failed to fetch users:', err);
    }
  };

  const handleSwitchUser = (user) => {
    localStorage.setItem('currentUser', JSON.stringify(user));
    setCurrentUser(user);
    setShowProfileModal(false);
    // Effects will trigger data refresh
  };

  const handleCreateUser = async (e) => {
    e.preventDefault();
    if (!newUserName.trim()) return;
    try {
      const resp = await axios.post('/api/users', { name: newUserName });
      setUsers([...users, resp.data]);
      setNewUserName('');
      handleSwitchUser(resp.data);
    } catch (err) {
      console.error('Failed to create user:', err);
    }
  };

  const showToast = (message, type = 'success') => {
    setToast({ message, type });
    setTimeout(() => {
      setToast({ message: '', type: null });
    }, 3000);
  };

  const handleExportProfile = async (user) => {
    try {
      // Temporarily override interceptor if needed or just use current headers
      const resp = await axios.get('/api/users/export', {
        headers: { 'X-User-Id': user.id }
      });
      const dataStr = "data:text/json;charset=utf-8," + encodeURIComponent(JSON.stringify(resp.data, null, 2));
      const downloadAnchorNode = document.createElement('a');
      downloadAnchorNode.setAttribute("href", dataStr);
      downloadAnchorNode.setAttribute("download", `profile_${user.name.toLowerCase().replace(/\s+/g, '_')}_bundle.json`);
      document.body.appendChild(downloadAnchorNode);
      downloadAnchorNode.click();
      downloadAnchorNode.remove();
    } catch (err) {
      console.error('Failed to export profile:', err);
      showToast('Failed to export profile bundle.', 'error');
    }
  };

  const handleImportProfile = async (e) => {
    const file = e.target.files[0];
    if (!file) return;

    const reader = new FileReader();
    reader.onload = async (event) => {
      try {
        const bundle = JSON.parse(event.target.result);
        await axios.post('/api/users/import', bundle);
        showToast('Profile imported successfully!');
        // Refresh everything
        fetchPapers();
        fetchCollections();
        fetchTags();
        fetchDashboardData();
        setShowProfileModal(false);
      } catch (err) {
        console.error('Failed to import profile:', err);
        showToast('Failed to import profile. Ensure it is a valid bundle JSON.', 'error');
      }
    };
    reader.readAsText(file);
  };

  const fetchSubscriptions = async () => {
    try {
      const resp = await axios.get('/api/subscriptions');
      setSubscriptions(resp.data);
    } catch (err) {
      console.error('Failed to fetch subscriptions:', err);
    }
  };

  const syncAllSubscriptions = async () => {
    try {
      // Get fresh list first
      const resp = await axios.get('/api/subscriptions');
      for (const sub of resp.data) {
        axios.post(`/api/subscriptions/${sub.id}/sync`).catch(err => 
          console.error(`Failed to sync sub ${sub.id}:`, err)
        );
      }
    } catch (err) {
      console.error('Failed to sync all subscriptions:', err);
    }
  };

  const handleAddSubscription = async (name, url) => {
    try {
      await axios.post('/api/subscriptions', { name, url });
      fetchSubscriptions();
    } catch (err) {
      console.error('Failed to add subscription:', err);
      showToast('Failed to add subscription. Ensure the URL is valid.', 'error');
    }
  };

  const handleDeleteSubscription = async (subId) => {
    try {
      await axios.delete(`/api/subscriptions/${subId}`);
      setSubscriptions(subscriptions.filter(s => s.id !== subId));
    } catch (err) {
      console.error('Failed to delete subscription:', err);
    }
  };

  const fetchTags = async () => {
    try {
      const resp = await axios.get('/api/tags');
      setTags(resp.data);
    } catch (err) {
      console.error('Failed to fetch tags:', err);
    }
  };

  const fetchCollections = async () => {
    try {
      const resp = await axios.get('/api/collections');
      setCollections(resp.data);
    } catch (err) {
      console.error('Failed to fetch collections:', err);
    }
  };

  const fetchConfiguredModel = async () => {
    try {
      const res = await axios.get('/api/settings/default_model');
      if (res.data.value) {
        setConfiguredModel(res.data.value);
      }
    } catch (err) {
      console.error("Failed to fetch model setting", err);
    }
  };

  const fetchPapers = async () => {
    try {
      const response = await axios.get('/api/papers');
      setLibrary(response.data);
      setTotalPaperCount(response.data.length);
    } catch (error) {
      console.error('Error fetching papers:', error);
    }
  };

  const handleFileUpload = async (file) => {
    if (!file || file.type !== 'application/pdf') {
      showToast('Please upload a PDF file.', 'error');
      return;
    }

    setIsUploading(true);
    setUploadStatus('Uploading and analyzing PDF...');
    
    const formData = new FormData();
    formData.append('paper', file);

    try {
      await axios.post('/api/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
      });
      setUploadStatus('Success! Refreshing library...');
      setTimeout(() => {
        fetchPapers();
        setIsUploading(false);
        setUploadStatus('');
      }, 1500);
    } catch (error) {
      console.error('Upload failed:', error);
      setUploadStatus('Upload failed: ' + (error.message || 'Unknown error'));
      // Keep error visible for 3 seconds
      setTimeout(() => {
        setIsUploading(false);
        setUploadStatus('');
      }, 3000);
    }
  };

  const handleDragOver = (e) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = (e) => {
    e.preventDefault();
    setIsDragging(false);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setIsDragging(false);
    const file = e.dataTransfer.files[0];
    handleFileUpload(file);
  };


  const handleArXivSearch = async (e) => {
    e?.preventDefault();
    if (!arxivUrl.trim()) return;

    setIsSearchingArXiv(true);
    setUploadStatus('Searching ArXiv...'); 
    try {
      const res = await axios.get(`/api/arxiv/search?query=${encodeURIComponent(arxivUrl)}`);
      const results = res.data.results || [];
      setSearchResults(results);
      
      // Auto-select if exactly one result and looks like an ID
      if (results.length === 1 && /^\d{4}\.\d{4,5}/.test(arxivUrl.trim())) {
         setSelectedSearchPapers(new Set([results[0].base_id]));
      } else {
         setSelectedSearchPapers(new Set());
      }
    } catch (err) {
      console.error('Search error:', err);
      setUploadStatus('Search failed. Check connection.');
      // Clear error after 5 seconds
      setTimeout(() => setUploadStatus(''), 5000);
    } finally {
      setIsSearchingArXiv(false);
      // Clear searching status if we have results
      setSearchResults(prev => {
        if (prev.length > 0) setUploadStatus('');
        return prev;
      });
    }
  };

  const toggleSearchSelection = (id) => {
    setSelectedSearchPapers(prev => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const handleBatchIngest = async () => {
    const papers = Array.from(selectedSearchPapers);
    if (papers.length === 0) return;

    setIsIngestingArXiv(true);
    const total = papers.length;
    let succeeded = 0;
    let failed = 0;

    for (const paperId of papers) {
      setUploadStatus(`Batch Ingesting (${succeeded + failed + 1}/${total}): ${paperId}...`);
      
      const paperData = searchResults.find(p => p.base_id === paperId);
      const titleParam = paperData ? `&title=${encodeURIComponent(paperData.title)}` : '';
      
      await new Promise((resolve) => {
        const eventSource = new EventSource(`/api/ingest/arxiv/stream?url=${encodeURIComponent(paperId)}${titleParam}`);
        
        eventSource.onmessage = (event) => {
          const data = JSON.parse(event.data);
          if (data.status) setUploadStatus(`[${succeeded + failed + 1}/${total}] ${data.status}`);
          
          if (data.paper_id || data.already_exists) {
            succeeded++;
            eventSource.close();
            resolve();
          } else if (data.error) {
            console.error(`Ingest error for ${paperId}:`, data.error);
            failed++;
            eventSource.close();
            resolve();
          }
        };
        
        eventSource.onerror = (err) => {
          console.error(`Stream error for ${paperId}:`, err);
          failed++; // Assume failure if connection is lost abruptly
          eventSource.close();
          resolve();
        };
      });
    }

    setUploadStatus(`Batch complete! Successfully processed ${succeeded} papers, ${failed} failed.`);
    
    // Refresh the library regardless of success/failure
    fetchPapers();
    
    setTimeout(() => {
      setIsIngestingArXiv(false);
      setUploadStatus('');
      if (succeeded > 0) {
        setArXivUrl('');
        setSearchResults([]);
        setSelectedSearchPapers(new Set());
      }
    }, 4000);
  };

  const formatSectionName = (name) => {
    return name
      .replace(/_/g, ' ')
      .replace(/\b\w/g, l => l.toUpperCase());
  };

  // Fetch all papers on mount and handle URL routing
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const paperId = params.get('paper');
    const sectionId = params.get('section');

    console.log("App mounted. Fetching papers...");
    fetch('/api/papers')
      .then(res => {
        setPaperLoadError(null);
        console.log("Fetch response status:", res.status);
        if (!res.ok) throw new Error("Network response was not ok " + res.statusText);
        return res.json();
      })
      .then(data => {
        console.log("Fetched library data:", data);
        setLibrary(data);
        setTotalPaperCount(data.length);
        if (paperId) {
          selectPaper(paperId, sectionId);
        } else {
          setLoading(false);
        }
      })
      .catch(err => {
        console.error("Failed to fetch library", err);
        setLoading(false);
        setPaperLoadError("Failed to connect to server. Please check if the backend is running. " + err.message);
      });
  }, []);

  const updateUrl = (paperId, sectionId) => {
    const url = new URL(window.location);
    if (paperId) {
      url.searchParams.set('paper', paperId);
      if (sectionId) {
        url.searchParams.set('section', sectionId);
      } else {
        url.searchParams.delete('section');
      }
    } else {
      url.searchParams.delete('paper');
      url.searchParams.delete('section');
    }
    window.history.pushState({}, '', url);
  };

  const selectPaper = async (paperId, sectionId = null) => {
    setLoading(true);
    setPaperLoadError(null);
    try {
      const res = await fetch(`/api/papers/${encodeURIComponent(paperId)}`);
      if (!res.ok) throw new Error("Failed to load paper " + res.statusText);
      const data = await res.json();
      setCurrentPaper(data);

      // "Touch" the paper to update last_read
      fetch(`/api/papers/${encodeURIComponent(paperId)}/touch`, { method: 'POST' })
        .catch(err => console.error('Touch failed:', err));
      
      // Restore translations and importances from backend chunks
      const savedTranslations = {};
      const savedImportances = {};
      data.sections.forEach(s => {
        savedTranslations[s.id] = {};
        s.chunks.forEach((chunk, idx) => {
          if (chunk.translation) {
            savedTranslations[s.id][idx] = chunk.translation;
          }
          if (chunk.importance) {
            savedImportances[`${s.id}_chunk_${idx}`] = chunk.importance;
          }
        });
      });
      setTranslations(savedTranslations);
      setImportances(savedImportances);
      
      fetchDeepSummary(paperId);
      fetchAnnotations(paperId);
      fetchImportanceHeatmap(paperId);
      
      if (!data.sections || data.sections.length === 0) {
        throw new Error("This paper has no parsed sections. It might have failed to process correctly.");
      }

      const targetSection = sectionId || data.sections[0].id;
      setActiveTab(targetSection);
      updateUrl(paperId, targetSection);
      
      setChatMessages([]);

      // Scroll to target section if provided
      if (sectionId) {
        setTimeout(() => {
          const element = document.getElementById(`section-${sectionId}`);
          if (element) {
            element.scrollIntoView({ behavior: 'smooth' });
          }
        }, 100);
      }
    } catch (err) {
      console.error("Failed to load paper", err);
      setPaperLoadError("Failed to load paper: " + err.message);
      // alert("Failed to load paper: " + err.message); // Replaced with UI error
    } finally {
      setLoading(false);
    }
  };

  const handleNavClick = (id) => {
    setActiveTab(id);
    updateUrl(currentPaper.id, id);
    const element = document.getElementById(`section-${id}`);
    if (element) {
      // Temporarily disable observer during manual scroll
      window._manualScrolling = true;
      element.scrollIntoView({ behavior: 'smooth' });
      setTimeout(() => {
        window._manualScrolling = false;
      }, 1000);
    }
  };

  const handleCreateCollection = async () => {
    if (!newCollectionName.trim()) return;
    try {
      await axios.post('/api/collections', { name: newCollectionName });
      setNewCollectionName('');
      setShowNewCollectionModal(false);
      fetchCollections();
      showToast('Collection created successfully!');
    } catch (err) {
      console.error('Create collection failed:', err);
      showToast('Failed to create collection', 'error');
    }
  };

  const handleDeleteCollection = (e, col) => {
    e.stopPropagation();
    setCollectionToDelete(col);
  };

  const confirmDeleteCollection = async () => {
    if (!collectionToDelete) return;
    try {
      await axios.delete(`/api/collections/${collectionToDelete.id}`);
      if (selectedCollectionId === collectionToDelete.id) {
        setSelectedCollectionId(null);
      }
      fetchCollections();
      setCollectionToDelete(null);
      showToast('Collection deleted successfully!');
    } catch (err) {
      console.error('Delete collection failed:', err);
      showToast('Failed to delete collection', 'error');
    }
  };

  const handleAddPaperToCollection = async (paperId, collectionId) => {
  try {
    await axios.post(`/api/collections/${collectionId}/papers/${paperId}`);
    fetchCollections(); // Refresh sidebar counts
    fetchActivityFeed(); // Refresh activity feed
    showToast('Paper added to collection!');
  } catch (err) {
    console.error('Failed to add paper to collection:', err);
    showToast('Failed to add paper to collection', 'error');
  }
};

  const handleRemovePaperFromCollection = async (paperId, collectionId) => {
  try {
    await axios.delete(`/api/collections/${collectionId}/papers/${paperId}`);
    if (selectedCollectionId) fetchCollectionPapers(selectedCollectionId);
    fetchCollections(); // Refresh sidebar counts
    fetchActivityFeed(); // Refresh activity feed
    showToast('Paper removed from collection');
  } catch (err) {
    console.error('Failed to remove paper from collection:', err);
    showToast('Failed to remove paper from collection', 'error');
  }
};

  const fetchCollectionPapers = async (id) => {
    try {
      const resp = await axios.get(`/api/collections/${id}/papers`);
      setLibrary(resp.data);
    } catch (err) {
      console.error('Failed to fetch collection papers:', err);
    }
  };

  const fetchTagPapers = async (id) => {
    try {
      const resp = await axios.get(`/api/tags/${id}/papers`);
      setLibrary(resp.data);
    } catch (err) {
      console.error('Failed to fetch tag papers:', err);
    }
  };

  const handleCreateTag = async () => {
    if (!newTagName.trim()) return;
    try {
      await axios.post('/api/tags', { name: newTagName });
      setNewTagName('');
      setShowNewTagModal(false);
      fetchTags();
      showToast('Tag created successfully!');
    } catch (err) {
      console.error('Create tag failed:', err);
      showToast('Failed to create tag', 'error');
    }
  };

  const handleDeleteTag = (e, tag) => {
    e.stopPropagation();
    setTagToDelete(tag);
  };

  const confirmDeleteTag = async () => {
    if (!tagToDelete) return;
    try {
      await axios.delete(`/api/tags/${tagToDelete.id}`);
      if (selectedTagId === tagToDelete.id) setSelectedTagId(null);
      fetchTags();
      setTagToDelete(null);
      showToast('Tag deleted successfully!');
    } catch (err) {
      console.error('Delete tag failed:', err);
      showToast('Delete tag failed', 'error');
    }
  };

  const handleAddTagToPaper = async (paperId, tagId) => {
  try {
    await axios.post(`/api/papers/${paperId}/tags/${tagId}`);
    // Refresh papers list to show new tag chip
    if (selectedTagId) fetchTagPapers(selectedTagId);
    else if (selectedCollectionId) fetchCollectionPapers(selectedCollectionId);
    else fetchPapers();
    fetchTags(); // Refresh sidebar counts
    fetchActivityFeed(); // Refresh activity feed
    showToast('Tag added to paper!');
  } catch (err) {
    console.error('Failed to add tag to paper:', err);
    showToast('Failed to add tag to paper', 'error');
  }
};

  const handleRemoveTagFromPaper = async (paperId, tagId) => {
  try {
    await axios.delete(`/api/papers/${paperId}/tags/${tagId}`);
    if (selectedTagId) fetchTagPapers(selectedTagId);
    else if (selectedCollectionId) fetchCollectionPapers(selectedCollectionId);
    else fetchPapers();
    fetchDashboardData(); // Refresh dashboard lists too
    fetchTags(); // Refresh sidebar counts
    fetchActivityFeed(); // Refresh activity feed
    showToast('Tag removed from paper');
  } catch (err) {
    console.error('Failed to remove tag from paper:', err);
    showToast('Failed to remove tag from paper', 'error');
  }
};

  const renderPaperCard = (paper) => (
    <div key={paper.id} className="paper-card" onClick={() => selectPaper(paper.id)}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
        <h3>{paper.title}</h3>
        <div style={{ display: 'flex', gap: '4px' }}>
          <div className="card-actions-dropdown">
            <button 
              className="action-icon-btn" 
              onClick={(e) => e.stopPropagation()}
              title="Collection Actions"
            >
              ﹢
            </button>
            <div className="action-dropdown-list">
              {collections.length > 0 ? (
                 collections.map(col => (
                   <div 
                     key={col.id} 
                     onClick={(e) => { e.stopPropagation(); handleAddPaperToCollection(paper.id, col.id); }}
                   >
                     Add to: {col.name}
                   </div>
                 ))
              ) : (
                 <div className="disabled">No collections created</div>
              )}
              {selectedCollectionId && (
                <div 
                  className="danger" 
                  onClick={(e) => { e.stopPropagation(); handleRemovePaperFromCollection(paper.id, selectedCollectionId); }}
                >
                  Remove from Collection
                </div>
              )}
            </div>
          </div>
          <div className="card-actions-dropdown">
            <button 
              className="action-icon-btn" 
              onClick={(e) => e.stopPropagation()}
              title="Tag Actions"
            >
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M20.59 13.41l-7.17 7.17a2 2 0 0 1-2.83 0L2 12V2h10l8.59 8.59a2 2 0 0 1 0 2.82zM7 7h.01"/></svg>
            </button>
            <div className="action-dropdown-list" style={{ minWidth: '180px' }}>
              <div style={{ padding: '8px 16px', fontSize: '0.7rem', color: 'var(--accent-blue)', fontWeight: 700 }}>ADD TAG</div>
              {tags.length > 0 ? (
                tags.filter(t => !paper.tags?.some(pt => pt.id === t.id)).map(tag => (
                  <div 
                    key={tag.id} 
                    onClick={(e) => { e.stopPropagation(); handleAddTagToPaper(paper.id, tag.id); }}
                  >
                    #{tag.name}
                  </div>
                ))
              ) : (
                <div className="disabled">No tags created</div>
              )}
              {paper.tags?.length > 0 && (
                <>
                  <div style={{ padding: '8px 16px', fontSize: '0.7rem', color: '#ff6b6b', fontWeight: 700, borderTop: '1px solid var(--border-color)', marginTop: '4px' }}>REMOVE TAG</div>
                  {paper.tags.map(tag => (
                    <div 
                      key={tag.id} 
                      className="danger"
                      onClick={(e) => { e.stopPropagation(); handleRemoveTagFromPaper(paper.id, tag.id); }}
                    >
                      Remove #{tag.name}
                    </div>
                  ))}
                </>
              )}
            </div>
          </div>
          <button 
            className="delete-btn"
            onClick={(e) => handleDeleteClick(e, paper)}
            title="Permanently Delete Paper from Library"
          >
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M3 6h18M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>
          </button>
        </div>
      </div>
      <div className="paper-tags">
        {paper.tags?.map(tag => (
          <span key={tag.id} className="tag-chip">#{tag.name}</span>
        ))}
      </div>
      <p>Added: {new Date(paper.date_added).toLocaleDateString()}</p>
      <div className="card-footer">Read Now →</div>
    </div>
  );

  useEffect(() => {
    if (selectedCollectionId) {
      setSelectedTagId(null);
      fetchCollectionPapers(selectedCollectionId);
    } else if (selectedTagId) {
      setSelectedCollectionId(null);
      fetchTagPapers(selectedTagId);
    } else {
      fetchPapers();
    }
  }, [selectedCollectionId, selectedTagId]);

  // Scroll Spy: Update active section based on visibility
  useEffect(() => {
    if (!currentPaper) return;

    const observerOptions = {
      root: readerRef.current,
      rootMargin: '-10% 0px -80% 0px', // Target the upper part of the viewport
      threshold: 0
    };

    const observerCallback = (entries) => {
      if (window._manualScrolling) return;

      entries.forEach(entry => {
        if (entry.isIntersecting) {
          const sectionId = entry.target.id.replace('section-', '');
          setActiveTab(sectionId);
          updateUrl(currentPaper.id, sectionId);
        }
      });
    };

    const observer = new IntersectionObserver(observerCallback, observerOptions);
    
    const sections = document.querySelectorAll('.section-card');
    sections.forEach(section => observer.observe(section));

    return () => observer.disconnect();
  }, [currentPaper]);

  const formatTime = (isoString) => {
    if (!isoString) return '';
    const date = new Date(isoString);
    const now = new Date();
    const diffInSeconds = Math.floor((now - date) / 1000);

    if (diffInSeconds < 60) return 'Just now';
    if (diffInSeconds < 3600) return `${Math.floor(diffInSeconds / 60)}m ago`;
    if (diffInSeconds < 86400) return `${Math.floor(diffInSeconds / 3600)}h ago`;
    
    // For older dates, show precise time
    return date.toLocaleString([], { 
      year: 'numeric', 
      month: 'short', 
      day: 'numeric', 
      hour: '2-digit', 
      minute: '2-digit', 
      second: '2-digit' 
    });
  };

  const backToLibrary = () => {
    setCurrentPaper(null);
    updateUrl(null, null);
  };

  const fetchAnnotations = async (paperId) => {
    try {
      const res = await axios.get(`/api/papers/${encodeURIComponent(paperId)}/annotations`);
      setAnnotations(res.data);
    } catch (err) {
      console.error("Failed to fetch annotations", err);
    }
  };

  const fetchImportanceHeatmap = async (paperId) => {
    try {
      const response = await axios.get(`/api/papers/${paperId}/importance-heatmap`);
      const heatmap = {};
      response.data.forEach(item => {
        const key = item.section_id || item.content_hash;
        heatmap[key] = { avg: item.average_importance, count: item.rater_count };
      });
      setImportanceHeatmap(heatmap);
    } catch (error) {
      console.error("Error fetching heatmap:", error);
    }
  };

  const handleRateImportance = async (paperId, sectionId, contentHash, importanceValue) => {
    try {
      await axios.post(`/api/papers/${paperId}/importance`, {
        section_id: sectionId,
        content_hash: contentHash,
        importance: importanceValue
      });
      // Refresh heatmap
      fetchImportanceHeatmap(paperId);
      // Update local importance state if it's a section
      if (sectionId) {
        setImportances(prev => ({ ...prev, [sectionId]: importanceValue }));
      }
    } catch (error) {
        console.error("Error rating section:", error);
    }
  };

  const handleMouseUp = (e, sectionId) => {
    const sel = window.getSelection();
    if (!sel || sel.isCollapsed || !sel.toString().trim()) {
      // If we clicked outside the current selection or empty space, clear it
      if (!e?.target?.closest('.selection-toolbar') && !e?.target?.closest('.annotation-mark')) {
         setSelection(null);
      }
      return;
    }

    const text = sel.toString().trim();
    const range = sel.getRangeAt(0);
    const rect = range.getBoundingClientRect();

    setSelection({
      text,
      paper_id: currentPaper.id,
      section_id: sectionId,
      rect: {
        top: rect.top, // Use viewport relative top
        left: rect.left,
        width: rect.width
      }
    });
    setAnnotationComment('');
  };
  const saveNewAnnotation = async () => {
    if (!selection) return;
    
    const newAnnot = {
      paper_id: selection.paper_id,
      section_id: selection.section_id,
      text: selection.text,
      comment: annotationComment,
      color: annotationColor,
      author: 'admin'
    };

    try {
      const res = await axios.post('/api/annotations', newAnnot);
      if (res.data.success) {
        setAnnotations(prev => [...prev, { ...newAnnot, id: res.data.id, created_at: new Date().toISOString() }]);
        setSelection(null);
        window.getSelection().removeAllRanges();
        fetchActivityFeed();
        showToast('Annotation saved!');
      }
    } catch (err) {
      console.error("Failed to save annotation", err);
      showToast("Failed to save annotation", "error");
    }
  };

  const handleDeleteAnnotation = async (id) => {
    try {
      await axios.delete(`/api/annotations/${id}`);
      setAnnotations(prev => prev.filter(a => a.id !== id));
      fetchActivityFeed();
      showToast('Annotation deleted');
    } catch (err) {
      console.error("Failed to delete annotation", err);
    }
  };

  const handleTranslate = (sectionId, text, force = false) => {
    return new Promise((resolve, reject) => {
      setActiveTranslations(prev => new Set(prev).add(sectionId));
      setTranslationErrors(prev => ({ ...prev, [sectionId]: null }));
      
      if (force) {
        setTranslations(prev => ({ ...prev, [sectionId]: {} }));
      }

      // Close existing if any
      if (eventSources.current[sectionId]) {
        eventSources.current[sectionId].close();
      }
      
      const eventSource = new EventSource(`/api/translate/stream?sectionId=${sectionId}&force=${force}`);
      eventSources.current[sectionId] = eventSource;

      eventSource.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          
          if (data.error) {
            console.error('Streaming error:', data.error);
            setTranslationErrors(prev => ({ ...prev, [sectionId]: data.error }));
            eventSource.close();
            setActiveTranslations(prev => {
              const newSet = new Set(prev);
              newSet.delete(sectionId);
              return newSet;
            });
            reject(new Error(data.error));
            return;
          }

          let newText = undefined;
          if (data.text !== undefined) {
            newText = data.text.replace(/\[\[VAL:.*?\]\]/g, '').trim(); 
          } else if (data.translation) {
            newText = data.translation.replace(/\[\[VAL:.*?\]\]/g, '').trim();
          }

          if (data.index !== undefined && newText !== undefined) {
            if (data.importance !== undefined) {
              setImportances(prevImp => {
                const chunkKey = `${sectionId}_chunk_${data.index}`;
                const current = prevImp[chunkKey] || 1;
                // Only update if it's higher or if it's currently 1 (accept 1 as baseline)
                // This prevents "disappearing" colors if LLM misses the marker in re-translation
                if (data.importance > current || (current === 1 && data.importance === 1)) {
                   return { ...prevImp, [chunkKey]: data.importance };
                }
                return prevImp;
              });
            }

            setTranslations(prev => {
              const sectionTrans = prev[sectionId] || {};
              // Don't overwrite with empty unless it's the very first part of a chunk
              if (!newText && sectionTrans[data.index]) return prev;

              const newState = {
                ...prev,
                [sectionId]: {
                  ...sectionTrans,
                  [data.index]: newText
                }
              };
              return newState;
            });
          }

          if (data.done) {
            console.log(`Translation for ${sectionId} completed.`);
            eventSource.close();
            delete eventSources.current[sectionId];
            setActiveTranslations(prev => {
              const newSet = new Set(prev);
              newSet.delete(sectionId);
              return newSet;
            });
            setTranslationTasks(prev => ({
              ...prev,
              [sectionId]: { ...prev[sectionId], status: 'completed' }
            }));
            // Slight delay before resolving to allow state to settle
            setTimeout(resolve, 300);
          }
        } catch (err) {
          console.error('Error parsing translation stream message:', err, event.data);
          reject(err);
        }
      };

      eventSource.onerror = (err) => {
        console.error('EventSource failed:', err);
        setTranslationErrors(prev => ({ ...prev, [sectionId]: 'Connection interrupted. It might resume or need a retry.' }));
        eventSource.close();
        delete eventSources.current[sectionId];
        setActiveTranslations(prev => {
          const newSet = new Set(prev);
          newSet.delete(sectionId);
          return newSet;
        });
        reject(err);
      };
    });
  };

  const handleTranslateAll = async () => {
    if (!currentPaper || isTranslatingAll) return;
    
    setIsTranslatingAll(true);
    setOverallProgress(0);
    
    const sections = currentPaper.sections;
    let completedCount = 0;
    
    for (let i = 0; i < sections.length; i++) {
      const section = sections[i];
      
      // Skip if already has translation and not forced (or we can just do all)
      const hasTranslation = translations[section.id] && Object.keys(translations[section.id]).length > 0;
      
      if (!hasTranslation) {
        try {
          await handleTranslate(section.id, section.content);
        } catch (err) {
          console.error(`Failed to translate section ${section.id}:`, err);
          // Continue to next section anyway?
        }
      }
      
      completedCount++;
      setOverallProgress(Math.round((completedCount / sections.length) * 100));
    }
    
    setIsTranslatingAll(false);
  };

  const handlePause = async (sectionId) => {
    try {
      await axios.post(`/api/translate/pause?sectionId=${sectionId}`);
      setTranslationTasks(prev => ({
        ...prev,
        [sectionId]: { ...prev[sectionId], status: 'paused' }
      }));
    } catch (error) {
      console.error('Failed to pause translation:', error);
    }
  };

  const handleResume = async (sectionId) => {
    try {
      await axios.post(`/api/translate/resume?sectionId=${sectionId}`);
      setTranslationTasks(prev => ({
        ...prev,
        [sectionId]: { ...prev[sectionId], status: 'running' }
      }));
    } catch (error) {
      console.error('Failed to resume translation:', error);
    }
  };

  const handleAbort = async (sectionId) => {
    try {
      await axios.post(`/api/translate/abort?sectionId=${sectionId}`);
      if (eventSources.current[sectionId]) {
        eventSources.current[sectionId].close();
        delete eventSources.current[sectionId];
      }
      setTranslationTasks(prev => ({
        ...prev,
        [sectionId]: { ...prev[sectionId], status: 'aborted' }
      }));
      setActiveTranslations(prev => {
        const newSet = new Set(prev);
        newSet.delete(sectionId);
        return newSet;
      });
    } catch (error) {
      console.error('Failed to abort translation:', error);
    }
  };

  const handleSendMessage = async () => {
    if (!userInput.trim()) return;

    const newMessages = [...chatMessages, { role: 'user', content: userInput }];
    setChatMessages(newMessages);
    setUserInput('');
    setIsTyping(true);

    try {
      const response = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          model: configuredModel,
          messages: [
            { role: 'system', content: `You are a helpful assistant specialized in AI research papers. Current paper: ${currentPaper.title}. Use the context to answer user questions.` },
            ...newMessages
          ]
        })
      });
      const result = await response.json();
      setChatMessages([...newMessages, result.choices[0].message]);
    } catch (error) {
      console.error('Chat error:', error);
      setChatMessages([...newMessages, { role: 'assistant', content: '抱歉，连接 LM Studio 失败。' }]);
    } finally {
      setIsTyping(false);
    }
  };

  if (loading && !currentPaper) {
    return (
      <div style={{ 
        height: '100vh', 
        display: 'flex', 
        alignItems: 'center', 
        justifyContent: 'center', 
        fontSize: '2rem', 
        color: 'white', 
        background: '#0d1117' 
      }}>
        Loading Library... (Check Console for errors)
      </div>
    );
  }



  const confirmDeletePaper = async () => {
    if (!paperToDelete) return;

    try {
      await axios.delete(`/api/papers/${encodeURIComponent(paperToDelete.id)}`);
      setLibrary(prev => prev.filter(p => p.id !== paperToDelete.id));
      setTotalPaperCount(prev => prev - 1);
      fetchCollections(); // Refresh sidebar counts
      fetchTags(); // Refresh sidebar counts
      setPaperToDelete(null);
      showToast('Paper deleted successfully!');
    } catch (error) {
      console.error('Failed to delete paper:', error);
      showToast('Failed to delete paper', 'error');
    }
  };


  const handleDeleteClick = (e, paper) => {
    e.stopPropagation();
    setPaperToDelete(paper);
  };

  const renderGlobalModals = () => {
    return (
      <>
        {paperToDelete && (
          <div className="modal-overlay" onClick={() => setPaperToDelete(null)}>
            <div className="modal-content" onClick={e => e.stopPropagation()}>
              <h3>Delete Paper?</h3>
              <p>Are you sure you want to delete "{paperToDelete.title}"? This action cannot be undone.</p>
              <div className="modal-actions">
                <button className="btn-secondary" onClick={() => setPaperToDelete(null)}>Cancel</button>
                <button className="btn-danger" onClick={confirmDeletePaper}>Delete</button>
              </div>
            </div>
          </div>
        )}

        {collectionToDelete && (
          <div className="modal-overlay" onClick={() => setCollectionToDelete(null)}>
            <div className="modal-content" onClick={e => e.stopPropagation()}>
              <h3>Delete Collection?</h3>
              <p>Are you sure you want to delete "{collectionToDelete.name}"? The papers inside will NOT be deleted.</p>
              <div className="modal-actions">
                <button className="btn-secondary" onClick={() => setCollectionToDelete(null)}>Cancel</button>
                <button className="btn-danger" onClick={confirmDeleteCollection}>Delete</button>
              </div>
            </div>
          </div>
        )}

        {tagToDelete && (
          <div className="modal-overlay" onClick={() => setTagToDelete(null)}>
            <div className="modal-content" onClick={e => e.stopPropagation()}>
              <h3>Delete Tag?</h3>
              <p>Are you sure you want to delete "#{tagToDelete.name}"? It will be removed from all papers.</p>
              <div className="modal-actions">
                <button className="btn-secondary" onClick={() => setTagToDelete(null)}>Cancel</button>
                <button className="btn-danger" onClick={confirmDeleteTag}>Delete</button>
              </div>
            </div>
          </div>
        )}

        {activityToDelete && (
          <div className="modal-overlay" onClick={() => setActivityToDelete(null)}>
            <div className="modal-content" onClick={e => e.stopPropagation()}>
              <h3>Undo Activity?</h3>
              <p>Are you sure you want to undo this activity?</p>
              <div className="modal-actions">
                <button className="btn-secondary" onClick={() => setActivityToDelete(null)}>Cancel</button>
                <button className="btn-danger" onClick={confirmUndoActivity}>Undo</button>
              </div>
            </div>
          </div>
        )}

        {showSummaryModal && (
          <div className="modal-overlay" onClick={() => setShowSummaryModal(false)}>
            <div className="modal-content deep-summary-modal premium-modal" onClick={e => e.stopPropagation()} style={{ maxWidth: '900px', width: '95%', borderRadius: '24px', overflow: 'hidden', border: '1px solid rgba(255, 255, 255, 0.1)', backdropFilter: 'blur(10px)' }}>
              <div className="modal-header" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '1.5rem 2rem', background: 'var(--bg-secondary)', borderBottom: '1px solid var(--border-color)' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                  <div style={{ width: '40px', height: '40px', borderRadius: '10px', background: 'linear-gradient(135deg, #007aff, #af52de)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: '1.2rem', boxShadow: '0 4px 12px rgba(0, 122, 255, 0.3)' }}>
                    ✨
                  </div>
                  <div>
                    <h3 style={{ margin: 0, fontSize: '1.2rem', fontWeight: 600 }}>
                      {deepSummary?.type === 'survey' ? 'AI Domain Evolution Review' : 'AI Deep Research Insight'}
                    </h3>
                    <p style={{ margin: 0, fontSize: '0.8rem', color: 'var(--text-dim)', marginTop: '2px' }}>
                      Powered by Expert Research Agent
                    </p>
                  </div>
                </div>
                <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
                  {deepSummary && !isGeneratingSummary && (
                    <button 
                      className="btn-ghost" 
                      style={{ fontSize: '0.85rem', display: 'flex', alignItems: 'center', gap: '6px', padding: '6px 12px' }}
                      onClick={() => handleGenerateDeepSummary(true)}
                    >
                      <span>🔄</span> Regenerate
                    </button>
                  )}
                  <button className="modal-close-btn" style={{ background: 'transparent', border: 'none', color: 'var(--text-secondary)', fontSize: '1.5rem', cursor: 'pointer' }} onClick={() => setShowSummaryModal(false)}>×</button>
                </div>
              </div>
              
              <div className="modal-body" style={{ maxHeight: '75vh', overflowY: 'auto', padding: '2rem' }}>
                {!deepSummary && isGeneratingSummary ? (
                  <div className="summary-loading" style={{ textAlign: 'center', padding: '4rem 0' }}>
                    <div className="loading-animation" style={{ marginBottom: '2rem' }}>
                      <div className="spinner" style={{ margin: '0 auto', width: '50px', height: '50px', border: '3px solid rgba(0, 122, 255, 0.1)', borderTopColor: '#007aff' }}></div>
                    </div>
                    <h4 style={{ fontSize: '1.3rem', marginBottom: '0.5rem' }}>Analyzing Paper DNA...</h4>
                    <p style={{ color: 'var(--text-secondary)', maxWidth: '400px', margin: '0 auto', lineHeight: 1.5 }}>
                      Synthesizing methodology, experimental results, and innovation vectors. This expert analysis usually takes 20-40 seconds.
                    </p>
                  </div>
                ) : deepSummary ? (
                  <div className="summary-layout" style={{ display: 'flex', flexDirection: 'column', gap: '2rem' }}>
                    {/* Top Highlight Card */}
                    <div className="summary-hero-card" style={{ background: 'linear-gradient(135deg, rgba(0, 122, 255, 0.08), rgba(175, 82, 222, 0.08))', padding: '1.5rem', borderRadius: '20px', border: '1px solid rgba(0, 122, 255, 0.15)', position: 'relative' }}>
                      <div style={{ position: 'absolute', top: '-10px', left: '20px', background: '#007aff', color: 'white', padding: '2px 10px', borderRadius: '8px', fontSize: '0.7rem', fontWeight: 'bold', textTransform: 'uppercase' }}>Key Takeaway</div>
                      <p style={{ margin: 0, fontSize: '1.25rem', fontWeight: 600, lineHeight: 1.4, color: 'var(--text-primary)' }}>
                        {deepSummary.one_sentence_takeaway}
                      </p>
                    </div>

                    <div className="summary-grid" style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '1.5rem' }}>
                      {/* Column 1 */}
                      <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
                        <section className="summary-card">
                          <h4 style={{ display: 'flex', alignItems: 'center', gap: '8px', color: '#007aff', fontSize: '0.9rem', marginBottom: '0.8rem', textTransform: 'uppercase', letterSpacing: '0.5px' }}>
                            <span>🎯</span> {deepSummary.type === 'survey' ? 'Domain Background' : 'Problem Definition'}
                          </h4>
                          <p style={{ margin: 0, fontSize: '0.95rem', lineHeight: 1.6, color: 'var(--text-secondary)' }}>{deepSummary.problem}</p>
                        </section>

                        <section className="summary-card">
                          <h4 style={{ display: 'flex', alignItems: 'center', gap: '8px', color: '#af52de', fontSize: '0.9rem', marginBottom: '0.8rem', textTransform: 'uppercase', letterSpacing: '0.5px' }}>
                            <span>🧩</span> {deepSummary.type === 'survey' ? 'Technical Roadmap' : 'Core Methodology'}
                          </h4>
                          <p style={{ margin: 0, fontSize: '0.95rem', lineHeight: 1.6, color: 'var(--text-secondary)' }}>{deepSummary.method_modules}</p>
                        </section>

                        <section className="summary-card">
                          <h4 style={{ display: 'flex', alignItems: 'center', gap: '8px', color: '#ffab00', fontSize: '0.9rem', marginBottom: '0.8rem', textTransform: 'uppercase', letterSpacing: '0.5px' }}>
                            <span>💡</span> {deepSummary.type === 'survey' ? 'Metric Analysis' : 'Innovation Vector'}
                          </h4>
                          <p style={{ margin: 0, fontSize: '0.95rem', lineHeight: 1.6, color: 'var(--text-secondary)' }}>{deepSummary.innovation_type}</p>
                        </section>
                      </div>

                      {/* Column 2 */}
                      <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
                        <section className="summary-card" style={{ background: 'rgba(52, 199, 89, 0.03)', border: '1px solid rgba(52, 199, 89, 0.1)' }}>
                          <h4 style={{ display: 'flex', alignItems: 'center', gap: '8px', color: '#34c759', fontSize: '0.9rem', marginBottom: '0.8rem', textTransform: 'uppercase', letterSpacing: '0.5px' }}>
                            <span>✅</span> {deepSummary.type === 'survey' ? 'Route Comparison' : 'Key Strengths'}
                          </h4>
                          <p style={{ margin: 0, fontSize: '0.95rem', lineHeight: 1.6, color: 'var(--text-secondary)' }}>{deepSummary.strengths}</p>
                        </section>

                        <section className="summary-card" style={{ background: 'rgba(255, 59, 48, 0.03)', border: '1px solid rgba(255, 59, 48, 0.1)' }}>
                          <h4 style={{ display: 'flex', alignItems: 'center', gap: '8px', color: '#ff3b30', fontSize: '0.9rem', marginBottom: '0.8rem', textTransform: 'uppercase', letterSpacing: '0.5px' }}>
                            <span>⚠️</span> {deepSummary.type === 'survey' ? 'Open Problems' : 'Limitations'}
                          </h4>
                          <p style={{ margin: 0, fontSize: '0.95rem', lineHeight: 1.6, color: 'var(--text-secondary)' }}>{deepSummary.limitations}</p>
                        </section>

                        <section className="summary-card">
                          <h4 style={{ display: 'flex', alignItems: 'center', gap: '8px', color: '#5856d6', fontSize: '0.9rem', marginBottom: '0.8rem', textTransform: 'uppercase', letterSpacing: '0.5px' }}>
                            <span>🛠️</span> {deepSummary.type === 'survey' ? 'Future Directions' : 'Reuse Potential'}
                          </h4>
                          <p style={{ margin: 0, fontSize: '0.95rem', lineHeight: 1.6, color: 'var(--text-secondary)' }}>{deepSummary.reuse_potential}</p>
                        </section>
                      </div>
                    </div>

                    {/* Full Width Comparison Table */}
                    {deepSummary.comparison_table && (
                      <section className="summary-table-section" style={{ background: 'var(--bg-secondary)', padding: '1.5rem', borderRadius: '20px', border: '1px solid var(--border-color)' }}>
                        <h4 style={{ display: 'flex', alignItems: 'center', gap: '8px', color: 'var(--text-primary)', fontSize: '1rem', marginBottom: '1.2rem' }}>
                          <span>📊</span> Systematic Comparison
                        </h4>
                        <div className="markdown-table-wrapper">
                          <ReactMarkdown 
                            remarkPlugins={[remarkMath, remarkGfm]} 
                            rehypePlugins={[[rehypeKatex, { strict: false, throwOnError: false }]]}
                          >
                            {deepSummary.comparison_table}
                          </ReactMarkdown>
                        </div>
                      </section>
                    )}

                    {/* Footer Metadata */}
                    <div className="summary-footer" style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem', borderTop: '1px solid var(--border-color)', paddingTop: '1.5rem' }}>
                      <div className="meta-item">
                        <span style={{ fontSize: '0.75rem', color: 'var(--text-dim)', textTransform: 'uppercase', display: 'block', marginBottom: '4px' }}>Worth Reproducing</span>
                        <span style={{ fontWeight: 600, color: deepSummary.worth_reproducing?.startsWith('是') || deepSummary.worth_reproducing?.toLowerCase().startsWith('yes') ? '#34c759' : 'var(--text-primary)' }}>
                          {deepSummary.worth_reproducing}
                        </span>
                      </div>
                      <div className="meta-item">
                        <span style={{ fontSize: '0.75rem', color: 'var(--text-dim)', textTransform: 'uppercase', display: 'block', marginBottom: '4px' }}>Target Reader</span>
                        <span style={{ fontWeight: 600 }}>{deepSummary.reader_profile}</span>
                      </div>
                    </div>
                  </div>
                ) : (
                  <div className="summary-error" style={{ textAlign: 'center', padding: '4rem 0' }}>
                    <div style={{ fontSize: '3rem', marginBottom: '1rem' }}>📄</div>
                    <h4 style={{ fontSize: '1.2rem', marginBottom: '0.5rem' }}>No Analysis Found</h4>
                    <p style={{ color: 'var(--text-secondary)', marginBottom: '2rem' }}>This paper hasn't been deep-summarized by AI yet.</p>
                    <button className="btn-primary" style={{ padding: '0.8rem 2.5rem', borderRadius: '12px', fontSize: '1rem', fontWeight: 600, boxShadow: '0 4px 15px rgba(0, 122, 255, 0.4)' }} onClick={() => handleGenerateDeepSummary()}>
                      Ignite AI Summary
                    </button>
                  </div>
                )}
              </div>
            </div>
          </div>
        )}

        {showNewCollectionModal && (
          <div className="collection-modal-overlay">
            <div className="collection-modal">
              <h3>Create New Collection</h3>
              <input 
                autoFocus
                type="text" 
                placeholder="Enter collection name..." 
                value={newCollectionName}
                onChange={(e) => setNewCollectionName(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleCreateCollection()}
              />
              <div className="modal-actions">
                <button onClick={() => setShowNewCollectionModal(false)}>Cancel</button>
                <button className="btn-primary" onClick={handleCreateCollection} disabled={!newCollectionName.trim()}>Create</button>
              </div>
            </div>
          </div>
        )}
        
        {showNewTagModal && (
          <div className="collection-modal-overlay">
            <div className="collection-modal">
              <h3>Create New Tag</h3>
              <input 
                autoFocus
                type="text" 
                placeholder="Enter tag name (e.g. LLM)..." 
                value={newTagName}
                onChange={(e) => setNewTagName(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleCreateTag()}
              />
              <div className="modal-actions">
                <button onClick={() => setShowNewTagModal(false)}>Cancel</button>
                <button className="btn-primary" onClick={handleCreateTag} disabled={!newTagName.trim()}>Create</button>
              </div>
            </div>
          </div>
        )}

        {showProfileModal && (
          <div className="collection-modal-overlay">
            <div className="modal-content profile-modal" onClick={e => e.stopPropagation()}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.5rem' }}>
                <h3 style={{ margin: 0 }}>Switch Profile</h3>
                <button className="close-btn" onClick={() => setShowProfileModal(false)}>×</button>
              </div>
              
              <div className="profile-list">
                {users.map(u => (
                  <div 
                    key={u.id} 
                    className={`profile-item ${currentUser?.id === u.id ? 'active' : ''}`}
                    onClick={() => handleSwitchUser(u)}
                  >
                    <div className="profile-avatar">{u.name[0].toUpperCase()}</div>
                    <div className="profile-info">
                      <span className="profile-name">{u.name}</span>
                      {currentUser?.id === u.id && <span className="profile-badge">Current</span>}
                    </div>
                    <button 
                      className="profile-export-btn" 
                      onClick={(e) => { e.stopPropagation(); handleExportProfile(u); }}
                      title="Export this profile to JSON"
                    >
                      📤
                    </button>
                  </div>
                ))}
              </div>

              <div className="profile-divider">or manage bundles</div>

              <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', marginBottom: '2rem' }}>
                <label className="btn-secondary" style={{ textAlign: 'center', cursor: 'pointer' }}>
                  📥 Import Single JSON Bundle
                  <input type="file" accept=".json" onChange={handleImportProfile} style={{ display: 'none' }} />
                </label>
                
                <div className="subscription-box">
                  <h4 style={{ margin: '0 0 1rem 0', fontSize: '0.9rem', color: 'var(--text-secondary)' }}>Automated Research Feeds</h4>
                  <div className="sub-list" style={{ marginBottom: '1rem' }}>
                    {subscriptions.map(sub => (
                      <div key={sub.id} className="sub-item" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', background: 'var(--bg-secondary)', padding: '0.5rem 0.8rem', borderRadius: '8px', marginBottom: '0.5rem', fontSize: '0.85rem' }}>
                        <div style={{ overflow: 'hidden' }}>
                          <div style={{ fontWeight: 600 }}>{sub.name}</div>
                          <div style={{ opacity: 0.6, fontSize: '0.75rem', whiteSpace: 'nowrap', textOverflow: 'ellipsis', overflow: 'hidden' }}>{sub.url}</div>
                        </div>
                        <button 
                          style={{ background: 'transparent', border: 'none', color: '#ff4444', cursor: 'pointer', fontSize: '1.2rem' }}
                          onClick={() => handleDeleteSubscription(sub.id)}
                        >
                          ×
                        </button>
                      </div>
                    ))}
                  </div>
                  
                  <form 
                    className="sub-add-form" 
                    style={{ display: 'flex', gap: '0.5rem' }}
                    onSubmit={(e) => {
                      e.preventDefault();
                      const name = e.target.subName.value;
                      const url = e.target.subUrl.value;
                      if (name && url) {
                        handleAddSubscription(name, url);
                        e.target.reset();
                      }
                    }}
                  >
                    <input name="subName" placeholder="Source Name" style={{ flex: 1, padding: '0.4rem', borderRadius: '4px', border: '1px solid var(--border-color)', background: 'var(--bg-primary)', color: 'var(--text-primary)', fontSize: '0.8rem' }} />
                    <input name="subUrl" placeholder="Bundle JSON URL" style={{ flex: 2, padding: '0.4rem', borderRadius: '4px', border: '1px solid var(--border-color)', background: 'var(--bg-primary)', color: 'var(--text-primary)', fontSize: '0.8rem' }} />
                    <button type="submit" className="btn-primary" style={{ padding: '0.4rem 0.8rem', fontSize: '0.8rem' }}>Add</button>
                  </form>
                </div>
              </div>

              <div className="profile-divider">or create new</div>

              <form onSubmit={handleCreateUser} className="profile-create-form">
                <input 
                  type="text" 
                  placeholder="New profile name..." 
                  value={newUserName}
                  onChange={(e) => setNewUserName(e.target.value)}
                />
                <button type="submit" className="btn-primary" disabled={!newUserName.trim()}>
                  Create & Switch
                </button>
              </form>
            </div>
          </div>
        )}
      </>
    );
  };

  // Settings View
  if (showSettings) {
    return <SettingsView onBack={() => {
      setShowSettings(false);
      fetchConfiguredModel(); // Refresh model in case it changed
    }} />;
  }

  // Library View
  if (!currentPaper) {
    return (
      <div className="library-container">
        <aside className="library-sidebar">
          <div className="sidebar-group">
            <div className="sidebar-label">LIBRARY</div>
            <button 
              className={`sidebar-btn ${(!selectedCollectionId && !selectedTagId) ? 'active' : ''}`}
              onClick={() => { setSelectedCollectionId(null); setSelectedTagId(null); }}
            >
              <div className="btn-content">
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20M4 19.5A2.5 2.5 0 0 0 6.5 22H20M4 19.5V3a2 2 0 0 1 2-2h14v16H6.5a2.5 2.5 0 0 0-2.5 2.5z"/></svg>
                <span>All Papers</span>
              </div>
              <span className="count-badge">{totalPaperCount}</span>
            </button>
          </div>

          <div className="sidebar-group">
            <div className="sidebar-label" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              COLLECTIONS
              <button 
                className="create-col-btn" 
                onClick={() => setShowNewCollectionModal(true)}
                title="New Collection"
              >
                +
              </button>
            </div>
            <div className="collections-list">
              {collections.filter(c => !c.name.startsWith('[S]')).map(col => (
                <div 
                  key={col.id} 
                  className={`sidebar-btn collection-item ${selectedCollectionId === col.id ? 'active' : ''}`}
                  onClick={() => {
                    setSelectedTagId(null);
                    setSelectedCollectionId(col.id);
                  }}
                >
                  <div className="btn-content">
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/></svg>
                    <span>{col.name}</span>
                  </div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                    <span className="count-badge">{col.paper_count || 0}</span>
                    <button className="col-del-btn" onClick={(e) => handleDeleteCollection(e, col)}>×</button>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="sidebar-group">
            <div className="sidebar-label">FEEDS & COLLABORATION</div>
            <div className="collections-list">
              {collections.filter(c => c.name.startsWith('[S]')).map(col => (
                <div 
                  key={col.id} 
                  className={`sidebar-btn collection-item feed-item ${selectedCollectionId === col.id ? 'active' : ''}`}
                  onClick={() => {
                    setSelectedTagId(null);
                    setSelectedCollectionId(col.id);
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px', overflow: 'hidden' }}>
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5"/></svg>
                    <span style={{ textOverflow: 'ellipsis', overflow: 'hidden', whiteSpace: 'nowrap' }}>{col.name.replace('[S] ', '')}</span>
                  </div>
                  <button className="col-del-btn" onClick={(e) => handleDeleteCollection(e, col.id)}>×</button>
                </div>
              ))}
              {collections.filter(c => c.name.startsWith('[S]')).length === 0 && (
                <div style={{ padding: '0.8rem', opacity: 0.4, fontSize: '0.8rem' }}>No active feeds.</div>
              )}
            </div>
          </div>

          <div className="sidebar-group">
            <div className="sidebar-label" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              TAGS
              <button 
                className="create-col-btn" 
                onClick={() => setShowNewTagModal(true)}
                title="New Tag"
              >
                +
              </button>
            </div>
            <div className="collections-list">
              {tags.filter(t => !t.name.startsWith('[S]')).map(tag => (
                <div 
                  key={tag.id} 
                  className={`sidebar-btn collection-item ${selectedTagId === tag.id ? 'active' : ''}`}
                  onClick={() => {
                    setSelectedCollectionId(null);
                    setSelectedTagId(tag.id);
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px', overflow: 'hidden' }}>
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M20.59 13.41l-7.17 7.17a2 2 0 0 1-2.83 0L2 12V2h10l8.59 8.59a2 2 0 0 1 0 2.82zM7 7h.01"/></svg>
                    <span style={{ textOverflow: 'ellipsis', overflow: 'hidden', whiteSpace: 'nowrap' }}>#{tag.name}</span>
                  </div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                    <span className="count-badge">{tag.paper_count || 0}</span>
                    <button className="col-del-btn" onClick={(e) => handleDeleteTag(e, tag)}>×</button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </aside>

        <div className="library-main">
        {renderGlobalModals()}
          
          <header className="library-header">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
              <div>
                <h1>
                  {selectedCollectionId 
                    ? collections.find(c => c.id === selectedCollectionId)?.name 
                    : (selectedTagId ? `#${tags.find(t => t.id === selectedTagId)?.name}` : 'My Academic Library')}
                </h1>
                <p>
                  {selectedCollectionId 
                    ? `Showing papers in this collection.` 
                    : (selectedTagId ? `Showing papers with this tag.` : 'Select a paper to start reading with AI assistance.')}
                </p>
              </div>
               <div style={{ display: 'flex', gap: '0.8rem' }}>
                <button 
                  className="manage-btn profile-toggle-btn" 
                  onClick={() => setShowProfileModal(true)}
                  title="Switch User Profile"
                >
                  👤 {currentUser?.name || 'Default User'}
                </button>
                <button 
                  className={`manage-btn ${!isUploadCollapsed ? 'active' : ''}`} 
                  onClick={() => setIsUploadCollapsed(!isUploadCollapsed)}
                  title={isUploadCollapsed ? "Show Upload Tools" : "Hide Upload Tools"}
                >
                  {isUploadCollapsed ? '➕ Add New Paper' : '➖ Close Upload'}
                </button>
                <button className="manage-btn" onClick={() => setShowSettings(true)}>
                  ⚙️ Manage & Settings
                </button>
              </div>
            </div>
          </header>

          <div className={`collapsible-upload-section ${isUploadCollapsed ? 'collapsed' : ''}`}>
            <div className="arxiv-ingest-container">
              <form onSubmit={handleArXivSearch} className="arxiv-form">
                <input 
                  type="text" 
                  placeholder="Paper Name, ArXiv URL or ID" 
                  value={arxivUrl}
                  onChange={(e) => setArXivUrl(e.target.value)}
                  disabled={isIngestingArXiv || isSearchingArXiv}
                  className="arxiv-input"
                />
                <button 
                  type="submit" 
                  disabled={isIngestingArXiv || isSearchingArXiv || !arxivUrl.trim()}
                  className="btn-primary"
                  style={{ minWidth: '140px' }}
                >
                  {isSearchingArXiv ? 'Searching...' : '🔍 Find & Ingest'}
                </button>
              </form>

              {searchResults.length > 0 && (
                <div className="search-results-area">
                  <div className="search-results-header">
                    <h3>Search Results ({searchResults.length})</h3>
                    <button 
                      className="btn-batch-ingest" 
                      onClick={handleBatchIngest}
                      disabled={selectedSearchPapers.size === 0 || isIngestingArXiv}
                      style={{ 
                        opacity: selectedSearchPapers.size > 0 ? 1 : 0.5,
                        cursor: selectedSearchPapers.size > 0 ? 'pointer' : 'not-allowed'
                      }}
                    >
                      🚀 Batch Ingest ({selectedSearchPapers.size})
                    </button>
                  </div>
                  <div className="search-results-grid">
                    {searchResults.map(paper => (
                      <div 
                        key={paper.id} 
                        className={`search-result-card ${selectedSearchPapers.has(paper.base_id) ? 'selected' : ''}`}
                        onClick={() => toggleSearchSelection(paper.base_id)}
                      >
                        <input 
                          type="checkbox" 
                          checked={selectedSearchPapers.has(paper.base_id)}
                          readOnly
                        />
                        <div className="search-result-info">
                          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '8px' }}>
                            <h4>{paper.title}</h4>
                            {paper.has_html && (
                              <span className="html-badge" title="High-quality HTML version available">HTML</span>
                            )}
                          </div>
                          <p className="author">{paper.author} • {new Date(paper.published).getFullYear()}</p>
                          <p className="summary">{paper.summary.substring(0, 150)}...</p>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {uploadStatus && (
                <div className="arxiv-progress">
                  {(isIngestingArXiv || isSearchingArXiv) && <div className="spinner-small"></div>}
                  <span>{uploadStatus}</span>
                </div>
              )}
              {paperLoadError && (
                <div style={{ 
                  backgroundColor: '#fee2e2', 
                  color: '#dc2626', 
                  padding: '1rem', 
                  borderRadius: '0.5rem', 
                  marginTop: '1rem',
                  border: '1px solid #f87171'
                }}>
                  <strong>Error:</strong> {paperLoadError}
                </div>
              )}
            </div>

            <div 
              className={`upload-container ${isDragging ? 'dragging' : ''}`}
              onDragOver={handleDragOver}
              onDragLeave={handleDragLeave}
              onDrop={handleDrop}
              onClick={() => document.getElementById('paper-upload').click()}
            >
              <input 
                type="file" 
                id="paper-upload" 
                className="file-input" 
                accept=".pdf"
                onChange={(e) => handleFileUpload(e.target.files[0])}
              />
              <div className="upload-icon">📄</div>
              <div className="upload-text">
                <h2>Upload New Paper</h2>
                <p>Drag and drop your PDF here, or click to browse</p>
              </div>
              {isUploading && (
                <div className="upload-status">
                  <div className="loader"></div>
                  <span>{uploadStatus}</span>
                </div>
              )}
            </div>
          </div>

          <div className="discovery-hub">
            {(!selectedCollectionId && !selectedTagId) ? (
              <>
                {activityFeed.length > 0 && (
                  <section className="hub-section">
                    <div className="section-header">
                      <h2>Recent Activity</h2>
                      <p>Highlights from your research network</p>
                    </div>
                    <div className="activity-feed">
                      {activityFeed.map((item, idx) => (
                        <div key={item.event_id || `act-${idx}`} className="activity-item">
                          <div className="activity-icon">
                            {item.activity_type === 'annotation' && '📝'}
                            {item.activity_type === 'tag_assignment' && '🏷️'}
                            {item.activity_type === 'collection_addition' && '📁'}
                          </div>
                          <div className="activity-content">
                            <div className="activity-header">
                              <span className="activity-user">
                                {item.user_id?.startsWith('[S]') || (item.user_id && item.user_id !== currentUser?.id) ? 'Collaborator' : 'You'}
                              </span>
                              {item.activity_type === 'annotation' && ' highlighted a passage in '}
                              {item.activity_type === 'tag_assignment' && ` tagged `}
                              {item.activity_type === 'collection_addition' && ` added to "${item.entity_name}" `}
                              <span className="activity-paper-link" onClick={(e) => { e.stopPropagation(); selectPaper(item.paper_id); }}>
                                {item.paper_title}
                              </span>
                            </div>
                            
                            {item.activity_type === 'annotation' && (
                              <div className="activity-excerpt">
                                "{item.content_summary?.substring(0, 150)}..."
                                {item.user_comment && (
                                  <div className="activity-comment">
                                    💡 <i>{item.user_comment}</i>
                                  </div>
                                )}
                              </div>
                            )}
                            
                            {item.activity_type === 'tag_assignment' && (
                              <div className="activity-tag">
                                Applied: <span className="tag-pill">#{item.entity_name}</span>
                              </div>
                            )}

                            <div className="activity-time">
                              {new Date(item.created_at).toLocaleString([], { dateStyle: 'short', timeStyle: 'short' })}
                            </div>
                          </div>
                          {(!item.user_id?.startsWith('[S]') && (!item.user_id || item.user_id === currentUser?.id)) && (
                             <button 
                              className="activity-del-btn" 
                              onMouseDown={(e) => e.stopPropagation()}
                              onClick={(e) => handleDeleteActivity(e, item)}
                              title="Undo/Delete Activity"
                            >
                              ×
                            </button>
                          )}
                        </div>
                      ))}
                    </div>
                  </section>
                )}
                {recentPapers.length > 0 && (
                  <section className="hub-section">
                    <div className="section-header">
                      <h2>Continue Reading</h2>
                      <p>Pick up where you left off</p>
                    </div>
                    <div className="paper-grid">
                      {recentPapers.map(paper => renderPaperCard(paper))}
                    </div>
                  </section>
                )}

                <section className="hub-section">
                  <div className="section-header">
                    <h2>Recently Added</h2>
                    <p>Latest imports to your library</p>
                  </div>
                  <div className="paper-grid">
                    {newestPapers.length > 0 ? (
                      newestPapers.map(paper => renderPaperCard(paper))
                    ) : (
                      <div className="empty-state-library">
                        <div className="empty-icon">📚</div>
                        <h3>Your library is empty</h3>
                        <p>Upload a PDF or search ArXiv to get started.</p>
                      </div>
                    )}
                  </div>
                </section>
              </>
            ) : (
              <section className="hub-section">
                <div className="paper-grid">
                  {library.length > 0 ? (
                    library.map(paper => renderPaperCard(paper))
                  ) : (
                    <div className="empty-state-library">
                      <div className="empty-icon">📂</div>
                      <h3>No papers found</h3>
                      <p>{selectedCollectionId ? 'This collection is empty.' : 'No papers found with this tag.'}</p>
                    </div>
                  )}
                </div>
              </section>
            )}
          </div>
        </div>
        {toast.message && (
          <div className={`status-toast ${toast.type}`}>
            {toast.message}
          </div>
        )}
      </div>
    );
  }

  const preprocessMath = (text) => {
    if (!text) return "";
    
    // Improved regex to catch:
    // 1. Backslash commands: \Sigma, \text{...}
    // 2. Simple equations with subscripts/superscripts: x_t, R_{t}, M^2
    // 3. Comparisons/equalities: a = b, x > 0
    // But avoid double wrapping if already $...$ or $$...$$
    
    // First, protect existing math blocks
    const protectedBlocks = [];
    let tempText = text.replace(/(\$\$[\s\S]*?\$\$|\$.*?\$)/g, (match) => {
      protectedBlocks.push(match);
      return `___MATH_PROTECTED_${protectedBlocks.length - 1}___`;
    });

    // Now wrap remaining candidate math
    // Look for patterns that look like LaTeX or equations
    const candidateRegex = /\b([A-Za-z0-9]+(?:_[A-Za-z0-9]+|[\^]\{?[A-Za-z0-9]+\}?|(?:\s*[=<>+\-*/]\s*[A-Za-z0-9_\^\\{}]+)+)|(?:\\[a-zA-Z]+(?:\{.*?\})?)+)\b/g;

    tempText = tempText.replace(candidateRegex, (match) => {
       // Avoid plain words
       if (/^[a-zA-Z]{3,}$/.test(match) && !match.includes('\\') && !match.includes('_') && !match.includes('^')) return match;
       return `$${match}$`;
    });

    // Restore protected blocks
    return tempText.replace(/___MATH_PROTECTED_(\d+)___/g, (_, i) => protectedBlocks[i]);
  };

  // Reader View
  return (
    <div className={`app-reader-grid ${isSidebarCollapsed ? 'left-collapsed' : ''} ${!isActionPanelOpen ? 'right-collapsed' : ''} ${isFocusMode ? 'focus-mode' : ''}`}>
      {selectedImage && (
        <div className="image-modal-overlay" onClick={() => setSelectedImage(null)}>
          <div className="image-modal-content" onClick={e => e.stopPropagation()}>
            <img src={selectedImage} alt="Enlarged Figure" />
            <button className="image-modal-close" onClick={() => setSelectedImage(null)}>×</button>
          </div>
        </div>
      )}
      {/* --- COLUMN 1: NAVIGATION --- */}
      <aside className="sidebar-nav">
        <div className="sidebar-header" onClick={backToLibrary}>
          <span>← Library</span>
        </div>
        
        <div className="sidebar-metadata">
          <div className="metadata-title">{currentPaper.title}</div>
          <div className="metadata-author">{currentPaper.author || 'Unknown Author'}</div>
        </div>

        <div className="sidebar-actions">
          <button 
            className={`translate-all-btn ${isTranslatingAll ? 'running' : ''}`}
            onClick={handleTranslateAll}
            disabled={isTranslatingAll}
          >
            {isTranslatingAll ? `Translating ${overallProgress}%` : 'Translate All'}
          </button>
        </div>

        <div className="section-nav">
          {currentPaper.sections.map((section) => {
            const commImport = importanceHeatmap[section.id]?.avg || 0;
            let sectionImport = 1;
            section.chunks?.forEach((chunk, idx) => {
              const imp = importances[`${section.id}_chunk_${idx}`] || chunk.importance || 1;
              if (imp > sectionImport) sectionImport = imp;
            });

            return (
              <div
                key={section.id}
                className={`nav-item ${activeTab === section.id ? 'active' : ''} importance-level-${sectionImport} ${commImport > 2 ? 'comm-hot' : ''}`}
                onClick={() => handleNavClick(section.id)}
              >
                <div className="nav-item-text">{formatSectionName(section.section_name)}</div>
                {commImport > 0 && (
                  <div className="comm-intensity-wrapper">
                    <div className="comm-intensity-bar" style={{ width: `${(commImport / 3) * 100}%` }}></div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </aside>

      {/* --- COLUMN 2: PRIMARY CONTENT --- */}
      <main className="content-primary">
        <header className="primary-header">
          <div className="header-left">
            <button 
              className="panel-toggle" 
              onClick={() => setIsSidebarCollapsed(!isSidebarCollapsed)}
            >
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><rect x="3" y="3" width="18" height="18" rx="2"/><path d="M9 3v18"/></svg>
            </button>
            
            <nav className="tab-nav">
              <button 
                className={`tab-btn ${activeView === 'paper' ? 'active' : ''}`}
                onClick={() => setActiveView('paper')}
              >
                Document
              </button>
              <button 
                className={`tab-btn ${activeView === 'overview' ? 'active' : ''}`}
                onClick={() => setActiveView('overview')}
              >
                Overview
              </button>
            </nav>
          </div>

          <div className="header-right">
            {activeView === 'paper' && (
              <div className="reading-mode-selector">
                <button 
                  className={`mode-btn ${readingMode === 'source' ? 'active' : ''}`}
                  onClick={() => setReadingMode('source')}
                  title="English Source Only"
                >
                  EN
                </button>
                <button 
                  className={`mode-btn ${readingMode === 'translation' ? 'active' : ''}`}
                  onClick={() => setReadingMode('translation')}
                  title="Chinese Translation Only"
                >
                  ZH
                </button>
                <button 
                  className={`mode-btn ${readingMode === 'bilingual' ? 'active' : ''}`}
                  onClick={() => setReadingMode('bilingual')}
                  title="Interleaved Bilingual Mode"
                >
                  双语
                </button>
              </div>
            )}
            {currentPaper.source_html && activeView === 'paper' && (
              <button 
                className={`action-btn-outline ${useNativeHtml ? 'active' : ''}`}
                onClick={() => setUseNativeHtml(!useNativeHtml)}
                title="Toggle Native ArXiv Layout"
              >
                📜 Native
              </button>
            )}
            <button 
              className={`action-btn-outline ${showHighValueOnly ? 'active' : ''}`}
              onClick={() => setShowHighValueOnly(!showHighValueOnly)}
              title="Community Heatmap"
            >
              🔥 Heatmap
            </button>
            <button 
              className="action-btn-outline" 
              onClick={() => setIsFocusMode(true)}
              title="Focus Mode"
            >
              ⛶
            </button>
            <button 
              className={`panel-toggle ${!isActionPanelOpen ? 'collapsed' : ''}`} 
              onClick={() => setIsActionPanelOpen(!isActionPanelOpen)}
              title={isActionPanelOpen ? "Hide Action Panel" : "Show Action Panel"}
            >
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><rect x="3" y="3" width="18" height="18" rx="2"/><path d="M15 3v18"/></svg>
            </button>
          </div>
        </header>

        {isTranslatingAll && (
          <div className="global-progress-container">
            <div className="global-progress-bar" style={{ width: `${overallProgress}%` }}></div>
            <div className="global-progress-text">Full Translation in Progress: {overallProgress}%</div>
          </div>
        )}

        {isFocusMode && (
          <button 
            className="exit-focus-btn" 
            onClick={() => setIsFocusMode(false)}
            title="Exit Focus Mode (Esc)"
          >
            ✕ Exit Focus Mode
          </button>
        )}

        <div className="scroll-viewport" ref={readerRef}>
          {activeView === 'paper' ? (
            <div className={`reader-surface ${showHighValueOnly ? 'heatmap-active' : ''}`}>
              {currentPaper.source_html && useNativeHtml ? (
                <div 
                  className="native-html-content"
                  dangerouslySetInnerHTML={{ __html: currentPaper.source_html }}
                  onMouseUp={(e) => handleMouseUp(e, 'native')}
                  onClick={(e) => {
                    const cite = e.target.closest('.ltx_cite');
                    if (cite) {
                      const href = cite.getAttribute('hash');
                      if (href) {
                        const target = document.getElementById(href.replace('#', ''));
                        if (target) target.scrollIntoView({ behavior: 'smooth' });
                      }
                    }
                  }}
                />
              ) : (
                currentPaper.sections.map((section) => {
                  const sectionId = section.id;
                  return (
                    <section key={sectionId} id={`section-${sectionId}`} className="section-card">
                      <div className="section-header">
                        <h2>{formatSectionName(section.section_name)}</h2>
                        <div className="translation-controls">
                          {!activeTranslations.has(sectionId) && (!translations[sectionId] || Object.keys(translations[sectionId]).length === 0) && (
                            <button className="translate-btn" onClick={() => handleTranslate(sectionId, section.content)}>Translate</button>
                          )}
                          {activeTranslations.has(sectionId) && (
                            <div className="active-controls">
                              <button className="control-btn" onClick={() => (translationTasks[sectionId]?.status === 'paused' ? handleResume(sectionId) : handlePause(sectionId))}>
                                {translationTasks[sectionId]?.status === 'paused' ? '▶' : '⏸'}
                              </button>
                              <button className="control-btn abort-btn" onClick={() => handleAbort(sectionId)}>✕</button>
                              <span className="translating-indicator">
                                <span className={`status-dot ${translationTasks[sectionId]?.status === 'paused' ? 'paused' : 'active'}`}></span>
                              </span>
                            </div>
                          )}
                        </div>
                      </div>

                      <div className="chunk-list">
                        {section.chunks.map((chunk, idx) => (
                          <ChunkPair 
                            key={chunk.id}
                            chunk={chunk}
                            translation={translations[section.id]?.[idx]}
                            importance={importances[`${section.id}_chunk_${idx}`] || chunk.importance}
                            communityImpact={importanceHeatmap[section.id] || importanceHeatmap[chunk.content_hash]}
                            paperId={currentPaper.id}
                            onRate={(imp) => handleRateImportance(currentPaper.id, section.id, chunk.content_hash, imp)}
                            isHovered={hoveredChunk?.sectionId === section.id && hoveredChunk?.index === idx}
                            onMouseEnter={() => setHoveredChunk({ sectionId: section.id, index: idx })}
                            onMouseLeave={() => setHoveredChunk(null)}
                            onMouseUp={(e) => handleMouseUp(e, sectionId)}
                            sectionAnnots={annotations.filter(a => a.section_id === sectionId)}
                            assets={section.assets}
                            references={currentPaper?.references}
                            onDeleteAnnotation={handleDeleteAnnotation}
                            onImageClick={setSelectedImage}
                            activeAnnotationId={activeAnnotationId}
                            setActiveAnnotationId={setActiveAnnotationId}
                            setIsActionPanelOpen={setIsActionPanelOpen}
                            readingMode={readingMode}
                          />
                        ))}
                      </div>
                    </section>
                  );
                })
              )}
            </div>
          ) : (
            <div className="overview-blog-surface">
              {deepSummary ? (
                <div className="blog-content">
                  <header className="blog-header">
                    <div className="blog-badge">{deepSummary.type?.toUpperCase() || 'RESEARCH SUMMARY'}</div>
                    <h1>Research Overview: {currentPaper.title}</h1>
                    <div className="blog-meta">AI-Generated Deep Analysis • {new Date().toLocaleDateString()}</div>
                  </header>

                  <section className="blog-section">
                    <h3>Core Abstract</h3>
                    <p className="blog-p">{deepSummary.abstract_summary || 'No abstract available.'}</p>
                  </section>

                  <section className="blog-section">
                    <h3>Key Contributions</h3>
                    <ul className="blog-list">
                      {deepSummary.key_contributions?.map((c, i) => <li key={i}>{c}</li>)}
                    </ul>
                  </section>

                  {deepSummary.comparison_table && (
                     <section className="blog-section">
                        <h3>Systematic Comparison</h3>
                        <div className="blog-table-wrapper">
                          <ReactMarkdown remarkPlugins={[remarkGfm]}>{deepSummary.comparison_table}</ReactMarkdown>
                        </div>
                     </section>
                  )}

                  <section className="blog-section">
                    <h3>Why it Matters</h3>
                    <p className="blog-p">{deepSummary.worth_reproducing}</p>
                  </section>

                  <div className="blog-footer">
                    <button className="btn-primary" onClick={() => handleGenerateDeepSummary(true)}>Regenerate Analysis</button>
                  </div>
                </div>
              ) : (
                <div className="empty-overview">
                  <div className="empty-icon">✨</div>
                  <h2>Deep Analysis Not Generated</h2>
                  <p>Let AI analyze the structural contributions and create a blog-style overview of this paper.</p>
                  <button className="btn-primary" onClick={() => handleGenerateDeepSummary()}>Generate Overview</button>
                </div>
              )}
            </div>
          )}
        </div>
      </main>

      {/* --- COLUMN 3: AI & ANNOTATIONS --- */}
      <aside className="action-panel">
        <header className="panel-header">
          <div className="panel-tabs">
            <button 
              className={`panel-tab-btn ${!activeAnnotationId ? 'active' : ''}`}
              onClick={() => setActiveAnnotationId(null)}
            >
              Assistant
            </button>
            <button 
              className={`panel-tab-btn ${activeAnnotationId ? 'active' : ''}`}
              onClick={() => {
                setIsActionPanelOpen(true);
                if (!activeAnnotationId) setActiveAnnotationId('list');
              }}
            >
              Notes ({annotations.length})
            </button>
          </div>
        </header>

        <div className="panel-scroll-content">
          {activeAnnotationId ? (
            <div className="notes-container">
              {annotations.map(annot => (
                <div 
                  key={annot.id} 
                  id={`annot-card-${annot.id}`}
                  className={`annotation-card ${activeAnnotationId === annot.id ? 'active' : ''}`}
                  style={{ borderLeftColor: annot.color || '#ffeb3b'}}
                  onClick={() => {
                    setActiveAnnotationId(annot.id);
                    const element = document.querySelector(`mark[data-annot-id="${annot.id}"]`);
                    element?.scrollIntoView({ behavior: 'smooth', block: 'center' });
                  }}
                >
                  <div className="card-ref-text">"{annot.text}"</div>
                  <div className="card-comment">{annot.comment}</div>
                  <div className="card-footer">
                    <span>{annot.author} • {formatTime(annot.created_at)}</span>
                    <button className="text-del-btn" onClick={(e) => { e.stopPropagation(); handleDeleteAnnotation(annot.id); }}>Delete</button>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="ai-chat-embedded">
              <div className="chat-messages">
                {chatMessages.length === 0 && (
                  <div className="chat-welcome">
                    <div className="bot-avatar">🤖</div>
                    <p>I'm your assistant for this paper. Highlight text to ask questions or type below.</p>
                  </div>
                )}
                {chatMessages.map((msg, i) => (
                  <div key={i} className={`message ${msg.role}`}>
                    <div className="message-content">
                      <ReactMarkdown remarkPlugins={[remarkGfm]}>{msg.content}</ReactMarkdown>
                    </div>
                  </div>
                ))}
                {isTyping && <div className="message assistant typing">Thinking...</div>}
                <div ref={chatEndRef} />
              </div>
              
              <div className="chat-input-area">
                <textarea 
                  placeholder="Ask a question..." 
                  value={userInput}
                  onChange={e => setUserInput(e.target.value)}
                  onKeyDown={e => {
                    if (e.key === 'Enter' && !e.shiftKey) {
                      e.preventDefault();
                      handleSendMessage();
                    }
                  }}
                />
                <button onClick={handleSendMessage} disabled={!userInput.trim() || isTyping}>
                  Send
                </button>
              </div>
            </div>
          )}
        </div>
      </aside>

      {selection && (
        <div 
          className="selection-toolbar"
          style={{ 
            top: selection.rect.top - 120, 
            left: selection.rect.left + (selection.rect.width / 2) - 150
          }}
          onClick={e => e.stopPropagation()}
        >
          <div className="color-picker">
            {['#ffeb3b', '#ffc107', '#8bc34a', '#4caf50', '#03a9f4', '#f44336'].map(c => (
              <button 
                key={c} 
                className={`color-btn ${annotationColor === c ? 'active' : ''}`}
                style={{ backgroundColor: c }}
                onClick={() => setAnnotationColor(c)}
              />
            ))}
          </div>
          <textarea 
            placeholder="Add a comment..." 
            value={annotationComment}
            onChange={e => setAnnotationComment(e.target.value)}
          />
          <div className="toolbar-actions">
            <button className="btn-secondary" onClick={() => setSelection(null)}>Cancel</button>
            <button className="btn-primary" onClick={saveNewAnnotation}>Highlight & Save</button>
          </div>
        </div>
      )}

      {toast.message && (
        <div className={`status-toast ${toast.type}`}>
          {toast.message}
        </div>
      )}
      {renderGlobalModals()}
    </div>
  );
}

export default App;

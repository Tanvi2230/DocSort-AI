
import { useEffect, useRef, useState } from 'react'
import './App.css'

const API = 'http://127.0.0.1:5000'

const categories = [
  { name: 'AWS', short: 'AW', description: 'Certificates', icon: 'aws' },
  { name: 'Google Cloud', short: 'GC', description: 'Certificates', icon: 'cloud' },
  { name: 'NPTEL', short: 'NP', description: 'Certificates', icon: 'nptel' },
  { name: 'Major Project Reports', short: 'PR', description: 'Reports', icon: 'project' },
  { name: 'Needs Review', short: 'RV', description: 'Documents to verify', icon: 'review' },
]

function App() {
  const [files, setFiles] = useState([])
  const [results, setResults] = useState([])
  const [uploadSummary, setUploadSummary] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [selectedCategory, setSelectedCategory] = useState('All Documents')
  const [allDocuments, setAllDocuments] = useState([])
  const [documents, setDocuments] = useState([])
  const [searchQuery, setSearchQuery] = useState('')
  const [searchResults, setSearchResults] = useState([])
  const [searching, setSearching] = useState(false)
  const [searchActive, setSearchActive] = useState(false)
  const [loadingDocs, setLoadingDocs] = useState(true)
  const [dragging, setDragging] = useState(false)
  const fileInputRef = useRef(null)

  const [driveConnected, setDriveConnected] = useState(false)
  const [driveEmail, setDriveEmail] = useState('')
  const [driveLoading, setDriveLoading] = useState(true)

  const checkDriveConnection = async () => {
    try {
      const response = await fetch(`${API}/google/status`, {
        credentials: 'include',
      })
      const data = await response.json()
      setDriveConnected(Boolean(data.connected))
      setDriveEmail(data.email || '')
    } catch {
      setDriveConnected(false)
      setDriveEmail('')
    } finally {
      setDriveLoading(false)
    }
  }

  const connectGoogleDrive = () => {
    window.location.href = `${API}/google/login`
  }

  const disconnectGoogleDrive = async () => {
    try {
      const response = await fetch(`${API}/google/disconnect`, {
        method: 'POST',
        credentials: 'include',
      })
      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.error || 'Could not disconnect Google Drive')
      }

      setDriveConnected(false)
      setDriveEmail('')
    } catch (err) {
      setError(err.message)
    }
  }

  const fetchAllDocuments = async () => {
    const responses = await Promise.all(
      categories.map((category) =>
        fetch(`${API}/documents/${encodeURIComponent(category.name)}`)
      )
    )

    const data = await Promise.all(
      responses.map(async (response) => {
        const result = await response.json()
        if (!response.ok) {
          throw new Error(result.error || 'Could not load documents')
        }
        return result
      })
    )

    return data.flatMap((item) => item.documents || [])
  }

  const updateAllDocuments = (combined) => {
    setAllDocuments(combined)
    if (selectedCategory === 'All Documents') {
      setDocuments(combined)
    }
  }

  const loadAllDocuments = async () => {
    setLoadingDocs(true)
    setError('')

    try {
      updateAllDocuments(await fetchAllDocuments())
    } catch (err) {
      setError(err.message)
    } finally {
      setLoadingDocs(false)
    }
  }

  useEffect(() => {
    let ignore = false

    fetchAllDocuments()
      .then((combined) => {
        if (!ignore) {
          setAllDocuments(combined)
          setDocuments(combined)
        }
      })
      .catch((err) => {
        if (!ignore) setError(err.message)
      })
      .finally(() => {
        if (!ignore) setLoadingDocs(false)
      })

    return () => {
      ignore = true
    }
  }, [])

  useEffect(() => {
    const timer = setTimeout(() => {
      checkDriveConnection()
    }, 0)

    return () => clearTimeout(timer)
  }, [])

  const handleFileChange = (event) => {
    const selectedFiles = Array.from(event.target.files || [])
    setFiles(selectedFiles)
    setResults([])
    setUploadSummary(null)
    setError('')
  }

  const addDroppedFiles = (event) => {
    event.preventDefault()
    setDragging(false)

    const droppedFiles = Array.from(event.dataTransfer.files || [])
    const pdfFiles = droppedFiles.filter(
      (file) =>
        file.type === 'application/pdf' ||
        file.name.toLowerCase().endsWith('.pdf')
    )

    if (pdfFiles.length === 0) {
      setError('Please drop PDF files only.')
      return
    }

    setFiles((previous) => [...previous, ...pdfFiles])
    setResults([])
    setUploadSummary(null)
    setError('')
  }

  const handleUpload = async () => {
    if (!files.length) {
      setError('Please select at least one PDF file.')
      return
    }

    setLoading(true)
    setError('')
    setResults([])
    setUploadSummary(null)

    const uploadedResults = []

    for (const file of files) {
      const formData = new FormData()
      formData.append('file', file)

      try {
        const response = await fetch(`${API}/upload`, {
          method: 'POST',
          body: formData,
          credentials: 'include',
        })

        const data = await response.json()

        if (response.status === 409 && data.duplicate) {
          uploadedResults.push({
            filename: file.name,
            error: 'Duplicate detected! This PDF has already been uploaded.',
            success: false,
            duplicate: true,
            existing_filename: data.existing_filename,
          })
        } else if (!response.ok) {
          uploadedResults.push({
            filename: file.name,
            error: data.error || data.message || 'Upload failed',
            success: false,
            duplicate: false,
          })
        } else {
          uploadedResults.push({
            ...data,
            filename: data.filename || file.name,
            success: true,
            duplicate: false,
          })
        }
      } catch (err) {
        uploadedResults.push({
          filename: file.name,
          error: err.message || 'Upload failed',
          success: false,
          duplicate: false,
        })
      }

      setResults([...uploadedResults])
    }

    const successfulUploads = uploadedResults.filter(
      (result) => result.success
    )

    const categoryCounts = {}
    categories.forEach((category) => {
      categoryCounts[category.name] = 0
    })

    successfulUploads.forEach((result) => {
      if (categoryCounts[result.category] !== undefined) {
        categoryCounts[result.category] += 1
      }
    })

    const duplicateCount = uploadedResults.filter(
      (result) => result.duplicate
    ).length

    const failedCount = uploadedResults.filter(
      (result) => !result.success && !result.duplicate
    ).length

    setUploadSummary({
      totalSaved: successfulUploads.length,
      categoryCounts,
      duplicateCount,
      failedCount,
    })

    setFiles([])

    if (fileInputRef.current) {
      fileInputRef.current.value = ''
    }

    setSelectedCategory('All Documents')
    setSearchActive(false)
    setLoading(false)

    await loadAllDocuments()
  }

  const openCategory = async (category) => {
    setSelectedCategory(category)
    setSearchActive(false)
    setSearchQuery('')
    setSearchResults([])
    setError('')

    if (category === 'All Documents') {
      setDocuments(allDocuments)
      return
    }

    setLoadingDocs(true)

    try {
      const response = await fetch(
        `${API}/documents/${encodeURIComponent(category)}`
      )
      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.error || 'Could not load documents')
      }

      setDocuments(data.documents || [])
    } catch (err) {
      setError(err.message)
    } finally {
      setLoadingDocs(false)
    }
  }

  const handleSearch = async (event) => {
    event.preventDefault()

    if (!searchQuery.trim()) {
      setSearchActive(false)
      setSearchResults([])
      return
    }

    setSearching(true)
    setSearchActive(true)
    setError('')

    try {
      const response = await fetch(
        `${API}/search?q=${encodeURIComponent(searchQuery.trim())}`
      )
      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.error || 'Search failed')
      }

      setSearchResults(data.results || [])
    } catch (err) {
      setError(err.message)
      setSearchResults([])
    } finally {
      setSearching(false)
    }
  }

  const clearSearch = () => {
    setSearchQuery('')
    setSearchResults([])
    setSearchActive(false)
  }

  const categoryCount = (name) =>
    allDocuments.filter((doc) => doc.category === name).length

  const displayedDocuments = searchActive ? searchResults : documents

  const pageTitle = searchActive
    ? 'Search results'
    : selectedCategory === 'All Documents'
      ? 'All documents'
      : selectedCategory

  const recentDocuments = allDocuments.slice(0, 3)

  return (
    <div className="app-shell redesigned-dashboard">

      {/* SIDEBAR */}
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-name">
            DocSort AI
            <small>Smart Document Organizer</small>
          </div>
        </div>

        <nav className="side-nav main-navigation">
          <button
            className={`nav-link ${
              selectedCategory === 'All Documents' && !searchActive ? 'active' : ''
            }`}
            onClick={() => openCategory('All Documents')}
          >
            <span className="nav-symbol">⌂</span>
            <span>Dashboard</span>
          </button>

          <button
            className={`nav-link ${
              selectedCategory !== 'All Documents' && !searchActive ? 'active' : ''
            }`}
            onClick={() => {
              document.getElementById('documents-section')?.scrollIntoView({
                behavior: 'smooth',
              })
            }}
          >
            <span className="nav-symbol">▱</span>
            <span>My Documents</span>
          </button>

          <button
            className="nav-link"
            onClick={() => {
              document.getElementById('categories-section')?.scrollIntoView({
                behavior: 'smooth',
              })
            }}
          >
            <span className="nav-symbol">⚙</span>
            <span>Categories</span>
          </button>

          <button
            className="nav-link"
            onClick={() => {
              document.getElementById('about-section')?.scrollIntoView({
                behavior: 'smooth',
              })
            }}
          >
            <span className="nav-symbol">ⓘ</span>
            <span>About</span>
          </button>
        </nav>

        <div className="sidebar-bottom">
          <div className="storage-card">
            <div className="storage-card-top">
              <span className="storage-indicator" />
              {driveConnected ? 'Google Drive connected' : 'Local storage'}
            </div>
            <p>
              {driveConnected
                ? driveEmail
                : 'Your documents are stored on this device.'}
            </p>
          </div>
          <div className="sidebar-version">DocSort AI · Personal workspace</div>
        </div>
      </aside>

      {/* MAIN CONTENT */}
      <main className="main-area">
        <header className="topbar">
          <div className="breadcrumb">
            DocSort AI <span>/</span> {pageTitle}
          </div>

          <div className="topbar-actions">
            {driveConnected ? (
              <div className="drive-connected-control">
                <span className="drive-status">
                  <span className="drive-green-dot" />
                  Google Drive Connected
                </span>
                <button
                  className="drive-connect-button"
                  onClick={disconnectGoogleDrive}
                >
                  Disconnect
                </button>
              </div>
            ) : (
              <button
                className="drive-connect-button"
                onClick={connectGoogleDrive}
                disabled={driveLoading}
              >
                {driveLoading ? 'Checking Drive...' : 'Connect Google Drive'}
              </button>
            )}

            <button className="profile-avatar" title={driveEmail || 'Profile'}>
              {driveEmail ? driveEmail.charAt(0).toUpperCase() : 'T'}
            </button>
          </div>
        </header>

        <div className="page-content">

          {/* GREETING */}
          <section className="welcome-heading">
            <div>
              <h1>
                Good Morning, <span>Tanvi!</span>
              </h1>
              <p>Your documents, neatly organized.</p>
            </div>
          </section>

          {/* STATS */}
          <section className="stats-grid redesigned-stats">
            <div className="stat-card stat-documents">
              <div className="stat-icon-large">▤</div>
              <div>
                <strong>{allDocuments.length}</strong>
                <span>Total Documents</span>
              </div>
            </div>

            <div className="stat-card stat-categories">
              <div className="stat-icon-large">▣</div>
              <div>
                <strong>{categories.length}</strong>
                <span>Categories</span>
              </div>
            </div>

            <div className="stat-card stat-quick">
              <div className="stat-icon-large">ϟ</div>
              <div>
                <strong>Quick Access</strong>
                <span>Just a click away!</span>
              </div>
            </div>
          </section>

          {/* DASHBOARD TWO COLUMN AREA */}
          <section className="dashboard-columns">

            <div className="dashboard-primary">

              {/* UPLOAD */}
              <section
                className={`upload-section redesigned-upload ${
                  dragging ? 'dragging' : ''
                }`}
                onDragOver={(event) => {
                  event.preventDefault()
                  setDragging(true)
                }}
                onDragLeave={() => setDragging(false)}
                onDrop={addDroppedFiles}
              >
                <div className="upload-cloud-icon">
                  <span>↑</span>
                </div>

                <div className="upload-content">
                  <div className="upload-copy">
                    <h2>Upload Documents</h2>
                    <p>
                      Drag &amp; drop your files here or click to browse
                    </p>
                    <span className="upload-format">
                      Supports: PDF files • Multiple files allowed
                    </span>

                    <button
                      className="browse-button"
                      onClick={() => fileInputRef.current?.click()}
                    >
                      ▰ &nbsp; Browse Files
                    </button>
                  </div>
                </div>

                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".pdf,application/pdf"
                  multiple
                  hidden
                  onChange={handleFileChange}
                />

                {files.length > 0 && (
                  <div className="selected-files">
                    <strong>{files.length} file(s) selected</strong>
                    <div className="selected-file-names">
                      {files.map((file, index) => (
                        <span key={`${file.name}-${index}`}>{file.name}</span>
                      ))}
                    </div>
                    <div className="selected-file-actions">
                      <button
                        onClick={() => {
                          setFiles([])
                          setUploadSummary(null)
                          if (fileInputRef.current) {
                            fileInputRef.current.value = ''
                          }
                        }}
                      >
                        Clear selection
                      </button>
                      <button
                        className="classify-button"
                        onClick={handleUpload}
                        disabled={loading}
                      >
                        {loading ? 'Processing...' : 'Upload & Classify'}
                      </button>
                    </div>
                  </div>
                )}

                {files.length === 0 && (
                  <button
                    className="hidden-classify-trigger"
                    onClick={handleUpload}
                    disabled={loading}
                  >
                    {loading ? 'Processing...' : 'Upload & Classify'}
                  </button>
                )}
              </section>

              {/* CATEGORY CARDS */}
              <section
                className="category-section redesigned-category-section"
                id="categories-section"
              >
                <div className="section-title-row">
                  <h2>▦ &nbsp; Categories</h2>
                </div>

                <div className="category-grid redesigned-category-grid">
                  {categories.map((category) => (
                    <button
                      className={`category-card category-${category.icon}`}
                      key={category.name}
                      onClick={() => openCategory(category.name)}
                    >
                      <div className="category-art">
                        {category.icon === 'aws' && <span className="aws-art">aws</span>}
                        {category.icon === 'cloud' && <span className="cloud-art">☁</span>}
                        {category.icon === 'nptel' && <span className="nptel-art">✺</span>}
                        {category.icon === 'project' && <span className="project-art">▤</span>}
                        {category.icon === 'review' && <span className="review-art">!</span>}
                      </div>

                      <strong>{category.name}</strong>
                      <small>{category.description}</small>

                      <div className="category-card-bottom">
                        <span>{categoryCount(category.name)} files</span>
                        <span>View Files →</span>
                      </div>
                    </button>
                  ))}
                </div>
              </section>

            </div>

            {/* RIGHT COLUMN */}
            <aside className="dashboard-secondary">

              {/* QUICK SEARCH */}
              <section className="quick-search-card">
                <h3><span>▥</span> Quick Search</h3>
                <form className="quick-search-form" onSubmit={handleSearch}>
                  <span>⌕</span>
                  <input
                    type="text"
                    placeholder="Search your files..."
                    value={searchQuery}
                    onChange={(event) => setSearchQuery(event.target.value)}
                  />
                  <button type="submit" disabled={searching}>
                    {searching ? '...' : '→'}
                  </button>
                </form>
              </section>

              {/* RECENT ACTIVITY */}
              <section className="recent-activity-card">
                <div className="recent-heading">
                  <h3><span>◷</span> Recent Activity</h3>
                  <button
                    onClick={() => {
                      openCategory('All Documents')
                      document.getElementById('documents-section')?.scrollIntoView({
                        behavior: 'smooth',
                      })
                    }}
                  >
                    See all →
                  </button>
                </div>

                {recentDocuments.length === 0 ? (
                  <p className="no-recent-files">
                    Your recent documents will appear here.
                  </p>
                ) : (
                  <div className="recent-list">
                    {recentDocuments.map((doc, index) => (
                      <a
                        className="recent-item"
                        href={doc.open_url}
                        target="_blank"
                        rel="noreferrer"
                        key={`${doc.stored_path}-${index}`}
                      >
                        <span className={`recent-file-icon recent-color-${index}`}>
                          ▣
                        </span>
                        <span className="recent-file-details">
                          <strong>{doc.filename}</strong>
                          <small>{doc.category}</small>
                        </span>
                      </a>
                    ))}
                  </div>
                )}
              </section>

            </aside>
          </section>

          {/* ERROR */}
          {error && <div className="error-message">{error}</div>}

          {/* CLASSIFICATION RESULTS */}
          {results.length > 0 && (
            <section className="results-section">
              <div className="section-title-row">
                <div>
                  <div className="eyebrow">UPLOAD ACTIVITY</div>
                  <h2>Classification results</h2>
                </div>
                <span className="result-total">{results.length} processed</span>
              </div>

              <div className="results-list">
                {results.map((result, index) => (
                  <div className="result-row" key={`${result.filename}-${index}`}>
                    <span className={`result-mark ${result.success ? 'success' : 'failed'}`}>
                      {result.success ? '✓' : result.duplicate ? '!' : '×'}
                    </span>
                    <div className="result-file">
                      <strong>{result.filename}</strong>
                      <span>
                        {result.success
                          ? `${result.original_filename ? `Renamed from ${result.original_filename} · ` : ''}Saved in ${result.category} · ${result.confidence}% model score`
                          : result.duplicate
                            ? 'DUPLICATE DETECTED — This PDF has already been uploaded.'
                            : result.error}
                      </span>
                    </div>
                    {result.success && <span className="saved-label">SAVED</span>}
                    {result.duplicate && <span className="saved-label">DUPLICATE</span>}
                  </div>
                ))}
              </div>
            </section>
          )}

          {/* UPLOAD SUMMARY */}
          {uploadSummary && (
            <section className="results-section">
              <div className="section-title-row">
                <div>
                  <div className="eyebrow">UPLOAD REPORT</div>
                  <h2>Document Organization Summary</h2>
                </div>
                <span className="result-total">Upload completed</span>
              </div>

              <div className="summary-total-card">
                <span className="summary-check">✓</span>
                <div>
                  <strong>{uploadSummary.totalSaved} file(s) saved successfully</strong>
                  <p>Your documents have been organized into their respective folders.</p>
                </div>
              </div>

              <div className="summary-category-list">
                {categories.map((category) => (
                  <div className="summary-category-row" key={category.name}>
                    <div className="summary-category-info">
                      <span className="category-symbol">{category.short}</span>
                      <span>{category.name}</span>
                    </div>
                    <strong>
                      {uploadSummary.categoryCounts[category.name] || 0}{' '}
                      {(uploadSummary.categoryCounts[category.name] || 0) === 1 ? 'file' : 'files'}
                    </strong>
                  </div>
                ))}
              </div>

              <div className="summary-extra">
                <div>
                  <span>Duplicate files</span>
                  <strong>{uploadSummary.duplicateCount}</strong>
                </div>
                <div>
                  <span>Failed uploads</span>
                  <strong>{uploadSummary.failedCount}</strong>
                </div>
              </div>
            </section>
          )}

          {/* DOCUMENT LIBRARY */}
          <section className="documents-section" id="documents-section">
            <div className="documents-heading">
              <div>
                <div className="eyebrow">FILE LIBRARY</div>
                <h2>{searchActive ? 'Matching documents' : 'My Documents'}</h2>
                <p>
                  {searchActive
                    ? `${searchResults.length} matching file(s)`
                    : `${displayedDocuments.length} file(s) in this view`}
                </p>
              </div>

              <form className="search-form" onSubmit={handleSearch}>
                <span className="search-icon">⌕</span>
                <input
                  type="text"
                  placeholder="Search filenames..."
                  value={searchQuery}
                  onChange={(event) => setSearchQuery(event.target.value)}
                />
                {searchQuery && (
                  <button type="button" className="clear-search" onClick={clearSearch}>
                    ×
                  </button>
                )}
                <button type="submit" disabled={searching}>
                  {searching ? '...' : 'Search'}
                </button>
              </form>
            </div>

            <div className="table-container">
              <table className="documents-table">
                <thead>
                  <tr>
                    <th>DOCUMENT NAME</th>
                    <th>CATEGORY</th>
                    <th>STORAGE LOCATION</th>
                    <th className="action-heading">ACTION</th>
                  </tr>
                </thead>
                <tbody>
                  {loadingDocs || searching ? (
                    <tr>
                      <td colSpan="4" className="empty-state">Loading documents...</td>
                    </tr>
                  ) : displayedDocuments.length === 0 ? (
                    <tr>
                      <td colSpan="4" className="empty-state">
                        <div className="empty-title">
                          {searchActive ? 'No matching documents' : 'No documents here yet'}
                        </div>
                        <span>
                          {searchActive
                            ? 'Try another filename or check your spelling.'
                            : 'Upload a PDF and it will appear here after classification.'}
                        </span>
                      </td>
                    </tr>
                  ) : (
                    displayedDocuments.map((doc, index) => (
                      <tr key={`${doc.stored_path}-${index}`}>
                        <td>
                          <div className="document-name">
                            <span className="pdf-mark">PDF</span>
                            <span title={doc.filename}>{doc.filename}</span>
                          </div>
                        </td>
                        <td><span className="table-category">{doc.category}</span></td>
                        <td>
                          <span className="location-text" title={doc.stored_path}>
                            {doc.stored_path}
                          </span>
                        </td>
                        <td className="action-cell">
                          <a
                            href={doc.open_url}
                            target="_blank"
                            rel="noreferrer"
                            className="open-document"
                          >
                            Open <span>↗</span>
                          </a>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>

            <div className="table-footer">
              <span>Showing {displayedDocuments.length} document(s)</span>
              <button onClick={loadAllDocuments}>↻ Refresh list</button>
            </div>
          </section>

          {/* FOOTER */}
          <footer className="page-footer" id="about-section">
            <span>Your files are safe with DocSort AI</span>
            <span>DOCSORT AI · Smart. Simple. Secure.</span>
          </footer>

        </div>
      </main>
    </div>
  )
}

export default App


import { useEffect, useState } from "react";
import {
  LayoutDashboard, FileText, PlusCircle, MapPin,
  AlertTriangle, Clock, CheckCircle, RefreshCw,
  Send, ShieldCheck, Activity, Crosshair, ExternalLink,
  ImagePlus, X, Bot, MessageCircle
} from "lucide-react";
import "./App.css";

const API = "http://127.0.0.1:8000/api/v1/complaints/";
const RAG_API = "http://127.0.0.1:8000/api/v1/rag/ask";

function getMapUrl(location) {
  if (!location) return "#";

  const value = location.trim();

  if (/^https?:\/\//i.test(value)) return value;

  const coordinates = value.match(
    /^\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*$/
  );

  if (coordinates) {
    return `https://www.google.com/maps?q=${coordinates[1]},${coordinates[2]}`;
  }

  return `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(value)}`;
}

function AdminComplaintPhoto({ complaintId }) {
  const [photoAvailable, setPhotoAvailable] = useState(true);

  if (!photoAvailable) {
    return <span style={{ color: "#888", fontSize: "12px" }}>No photo</span>;
  }

  const photoUrl = `${API}${complaintId}/photo`;

  return (
    <a href={photoUrl} target="_blank" rel="noopener noreferrer"
      title="View photograph" style={{ display: "inline-block", lineHeight: 0 }}>
      <img src={photoUrl} alt="Complaint evidence"
        onError={() => setPhotoAvailable(false)}
        style={{
          width: "70px", height: "70px", objectFit: "cover",
          borderRadius: "8px", border: "1px solid #ddd", cursor: "pointer"
        }} />
    </a>
  );
}

function App() {
  const [page, setPage] = useState("citizen");
  const [complaints, setComplaints] = useState([]);
  const [description, setDescription] = useState("");
  const [location, setLocation] = useState("");
  const [photo, setPhoto] = useState(null);
  const [photoPreview, setPhotoPreview] = useState("");
  const [loading, setLoading] = useState(false);
  const [gettingLocation, setGettingLocation] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  // AI Assistant state
  const [question, setQuestion] = useState("");
  const [chatMessages, setChatMessages] = useState([
    {
      role: "assistant",
      answer: "Hello! I'm CivicAI Assistant. Ask me about civic complaints, reporting procedures, locations, evidence or complaint follow-up."
    }
  ]);
  const [aiLoading, setAiLoading] = useState(false);

  async function loadComplaints() {
    try {
      const response = await fetch(API);
      if (!response.ok) throw new Error("Could not load complaints");

      const data = await response.json();
      setComplaints(data);
      setError("");
    } catch {
      setError("Cannot connect to CivicAI backend. Check that FastAPI is running.");
    }
  }

  useEffect(() => {
    loadComplaints();
  }, []);

  useEffect(() => {
    if (!photo) {
      setPhotoPreview("");
      return;
    }

    const previewUrl = URL.createObjectURL(photo);
    setPhotoPreview(previewUrl);

    return () => URL.revokeObjectURL(previewUrl);
  }, [photo]);

  function handlePhotoChange(event) {
    const selectedFile = event.target.files?.[0];

    setError("");
    setMessage("");

    if (!selectedFile) {
      setPhoto(null);
      return;
    }

    if (!["image/jpeg", "image/png"].includes(selectedFile.type)) {
      setError("Please select a JPG or PNG image.");
      event.target.value = "";
      setPhoto(null);
      return;
    }

    if (selectedFile.size > 5 * 1024 * 1024) {
      setError("The photograph must be 5 MB or smaller.");
      event.target.value = "";
      setPhoto(null);
      return;
    }

    setPhoto(selectedFile);
  }

  function removePhoto() {
    setPhoto(null);
    setPhotoPreview("");

    const fileInput = document.getElementById("complaint-photo");
    if (fileInput) fileInput.value = "";
  }

  function getCurrentLocation() {
    setError("");
    setMessage("");

    if (!navigator.geolocation) {
      setError("GPS location is not supported by this browser.");
      return;
    }

    setGettingLocation(true);

    navigator.geolocation.getCurrentPosition(
      (position) => {
        setLocation(
          `${position.coords.latitude}, ${position.coords.longitude}`
        );
        setGettingLocation(false);
        setMessage("Your current GPS coordinates have been captured.");
      },
      (err) => {
        setGettingLocation(false);

        if (err.code === 1) {
          setError("Location permission denied. Please allow location access in your browser.");
        } else if (err.code === 2) {
          setError("Your current location could not be detected. Try again or paste a Google Maps link.");
        } else {
          setError("Location request timed out. Please try again.");
        }
      },
      {
        enableHighAccuracy: true,
        timeout: 15000,
        maximumAge: 0
      }
    );
  }

  async function submitComplaint(event) {
    event.preventDefault();
    const selectedPhoto = photo;
    setLoading(true);
    setMessage("");
    setError("");

    try {
      const response = await fetch(API, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ description, location })
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail?.[0]?.msg || "Submission failed");
      }

      if (selectedPhoto) {
        const formData = new FormData();
        formData.append("photo", selectedPhoto);

        const photoResponse = await fetch(
          `${API}${data.id}/photo`,
          { method: "POST", body: formData }
        );

        if (!photoResponse.ok) {
          let photoError = "Photograph upload failed.";

          try {
            const photoData = await photoResponse.json();
            photoError = photoData.detail || photoError;
          } catch {
            // Keep default error.
          }

          setMessage(
            `Complaint submitted successfully! Category: ${data.category.replaceAll("_", " ")} | Priority: ${data.priority.toUpperCase()}`
          );

          setError(
            `Your complaint was saved, but the photograph could not be uploaded: ${photoError}`
          );

          setDescription("");
          setLocation("");
          setPhoto(null);
          await loadComplaints();
          return;
        }
      }

      setMessage(
        `Complaint submitted successfully! Category: ${data.category.replaceAll("_", " ")} | Priority: ${data.priority.toUpperCase()}${selectedPhoto ? " | Photograph uploaded." : ""}`
      );

      setDescription("");
      setLocation("");
      setPhoto(null);
      await loadComplaints();

    } catch (err) {
      setError(err.message || "Something went wrong.");
    } finally {
      setLoading(false);
    }
  }

  async function updateStatus(complaintId, newStatus) {
    try {
      const response = await fetch(
        `${API}${complaintId}/status`,
        {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ status: newStatus })
        }
      );

      if (!response.ok) throw new Error("Status update failed");

      await loadComplaints();
    } catch (err) {
      setError(err.message);
      await loadComplaints();
    }
  }

  // Send a question to the RAG backend.
  async function askAssistant(event) {
    event.preventDefault();

    const userQuestion = question.trim();
    if (!userQuestion || aiLoading) return;

    setChatMessages(previous => [
      ...previous,
      { role: "user", answer: userQuestion }
    ]);

    setQuestion("");
    setAiLoading(true);

    try {
      const response = await fetch(RAG_API, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: userQuestion })
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "AI Assistant request failed.");
      }

      setChatMessages(previous => [
        ...previous,
        {
          role: "assistant",
          answer: data.answer,
          sources: data.sources || []
        }
      ]);

    } catch (err) {
      setChatMessages(previous => [
        ...previous,
        {
          role: "assistant",
          answer: `Sorry, I couldn't get an answer. ${err.message}`
        }
      ]);
    } finally {
      setAiLoading(false);
    }
  }

  const high = complaints.filter(c => c.priority === "high").length;
  const medium = complaints.filter(c => c.priority === "medium").length;
  const resolved = complaints.filter(c => c.status === "resolved").length;

  return (
    <div className="app">

      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon">
            <ShieldCheck size={25} />
          </div>
          <div>
            <h2>CivicAI</h2>
            <span>SMART CITY PLATFORM</span>
          </div>
        </div>

        <p className="nav-label">MAIN MENU</p>

        <button
          className={page === "citizen" ? "nav-item active" : "nav-item"}
          onClick={() => setPage("citizen")}
        >
          <PlusCircle size={19} /> Citizen Portal
        </button>

        <button
          className={page === "admin" ? "nav-item active" : "nav-item"}
          onClick={() => setPage("admin")}
        >
          <LayoutDashboard size={19} /> Admin Dashboard
        </button>

        <button
          className={page === "ai" ? "nav-item active" : "nav-item"}
          onClick={() => setPage("ai")}
        >
          <Bot size={19} /> AI Assistant
        </button>

        <div className="sidebar-bottom">
          <div className="system-status">
            <span className="status-dot"></span>
            System interface active
          </div>
          <p>AI-powered civic grievance management</p>
        </div>
      </aside>

      <main className="main">

        <header className="topbar">
          <div>
            <span className="breadcrumb">CivicAI / </span>
            {page === "citizen"
              ? "Citizen Portal"
              : page === "admin"
                ? "Admin Dashboard"
                : "AI Assistant"}
          </div>

          <div className="top-right">
            <span className="live-dot"></span> System Online
          </div>
        </header>

        {page === "citizen" ? (

          <section className="content">

            <div className="hero">
              <div>
                <span className="eyebrow">BUILDING BETTER COMMUNITIES</span>
                <h1>Your voice can<br />make a difference.</h1>
                <p>
                  Report civic issues in your area. CivicAI helps identify
                  and prioritize complaints for faster attention.
                </p>
              </div>

              <div className="hero-art">
                <ShieldCheck size={90} strokeWidth={1.2} />
              </div>
            </div>

            <div className="section-heading">
              <div>
                <h2>Submit a Complaint</h2>
                <p>Tell us about an issue in your neighbourhood.</p>
              </div>

              <span className="secure-label">
                <ShieldCheck size={15} /> Civic reporting
              </span>
            </div>

            <div className="form-card">
              <form onSubmit={submitComplaint}>

                <label>Describe the civic issue</label>

                <textarea
                  value={description}
                  onChange={e => setDescription(e.target.value)}
                  placeholder="Example: A large pothole near the government school..."
                  minLength={10}
                  maxLength={1000}
                  required
                />

                <label>Exact location of the issue</label>

                <div className="location-input">
                  <MapPin size={19} />
                  <input
                    value={location}
                    onChange={e => setLocation(e.target.value)}
                    placeholder="Paste Google Maps link or enter GPS coordinates"
                    minLength={2}
                    maxLength={1000}
                    required
                  />
                </div>

                <button
                  type="button"
                  className="gps-button"
                  onClick={getCurrentLocation}
                  disabled={gettingLocation}
                >
                  <Crosshair size={17} />
                  {gettingLocation ? "Detecting location..." : "Use My Current Location"}
                </button>

                <p className="location-help">
                  You can paste a Google Maps link, enter coordinates
                  (example: 9.0192, 76.9220), or use your device GPS.
                </p>

                <div className="photo-upload-section">
                  <label htmlFor="complaint-photo">
                    Photograph of the issue (optional)
                  </label>

                  <div className="photo-upload-box">
                    {!photo || !photoPreview ? (
                      <label
                        htmlFor="complaint-photo"
                        className="photo-select-button"
                      >
                        <ImagePlus size={22} />
                        <span>Choose a photograph</span>
                        <small>JPG or PNG · Maximum 5 MB</small>
                      </label>
                    ) : (
                      <div className="photo-preview-container">
                        <img
                          src={photoPreview}
                          alt="Selected complaint"
                          className="photo-preview"
                        />

                        <div className="photo-preview-info">
                          <span>{photo?.name || "Selected image"}</span>
                          <small>
                            {(photo.size / (1024 * 1024)).toFixed(2)} MB
                          </small>
                        </div>

                        <button
                          type="button"
                          className="remove-photo-button"
                          onClick={removePhoto}
                          aria-label="Remove photograph"
                        >
                          <X size={18} />
                        </button>
                      </div>
                    )}
                  </div>

                  <input
                    id="complaint-photo"
                    type="file"
                    accept="image/jpeg,image/png"
                    onChange={handlePhotoChange}
                    className="photo-file-input"
                  />

                  <p className="location-help">
                    Add a clear photograph to help authorities understand the issue.
                  </p>
                </div>

                {message && <div className="success-message">{message}</div>}
                {error && <div className="error-message">{error}</div>}

                <div className="ai-note">
                  <Activity size={20} />
                  <div>
                    <strong>AI-assisted analysis</strong>
                    <p>
                      Your complaint will be automatically classified
                      and assigned an estimated priority.
                    </p>
                  </div>
                </div>

                <button className="submit-button" disabled={loading}>
                  <Send size={18} />
                  {loading ? "Submitting..." : "Submit Complaint"}
                </button>

              </form>
            </div>

            <div className="citizen-note">
              <ShieldCheck size={20} />
              <div>
                <strong>Every complaint matters.</strong>
                <p>
                  Your report helps authorities understand and respond
                  to local civic issues.
                </p>
              </div>
            </div>

          </section>

        ) : page === "admin" ? (

          <section className="content">

            <div className="dashboard-heading">
              <div>
                <span className="eyebrow">MANAGEMENT OVERVIEW</span>
                <h1>Admin Dashboard</h1>
                <p>Monitor and review citizen complaints.</p>
              </div>

              <button className="refresh-button" onClick={loadComplaints}>
                <RefreshCw size={17} /> Refresh
              </button>
            </div>

            {error && <div className="error-message">{error}</div>}

            <div className="stats-grid">

              <div className="stat-card">
                <span>Total Complaints</span>
                <div><FileText /><strong>{complaints.length}</strong></div>
              </div>

              <div className="stat-card red">
                <span>High Priority</span>
                <div><AlertTriangle /><strong>{high}</strong></div>
              </div>

              <div className="stat-card orange">
                <span>Medium Priority</span>
                <div><Clock /><strong>{medium}</strong></div>
              </div>

              <div className="stat-card green">
                <span>Resolved</span>
                <div><CheckCircle /><strong>{resolved}</strong></div>
              </div>

            </div>

            <div className="table-card">

              <div className="table-heading">
                <div>
                  <h2>Recent Complaints</h2>
                  <p>All submitted citizen reports</p>
                </div>

                <span className="count-label">
                  {complaints.length} records
                </span>
              </div>

              {complaints.length === 0 ? (
                <div className="empty-state">No complaints found yet.</div>
              ) : (
                <div className="table-scroll">
                  <table>
                    <thead>
                      <tr>
                        <th>COMPLAINT</th>
                        <th>PHOTOGRAPH</th>
                        <th>CATEGORY</th>
                        <th>LOCATION</th>
                        <th>PRIORITY</th>
                        <th>STATUS</th>
                      </tr>
                    </thead>

                    <tbody>
                      {complaints.map(c => (
                        <tr key={c.id}>
                          <td className="description-cell">{c.description}</td>

                          <td>
                            <AdminComplaintPhoto
                              key={c.id}
                              complaintId={c.id}
                            />
                          </td>

                          <td>{c.category.replaceAll("_", " ")}</td>

                          <td>
                            <div className="admin-location">
                              <span>{c.location}</span>
                              <a
                                href={getMapUrl(c.location)}
                                target="_blank"
                                rel="noopener noreferrer"
                              >
                                <ExternalLink size={13} /> View on Map
                              </a>
                            </div>
                          </td>

                          <td>
                            <span className={`priority ${c.priority}`}>
                              {c.priority}
                            </span>
                          </td>

                          <td>
                            <select
                              className="status-select"
                              value={c.status}
                              onChange={e => updateStatus(c.id, e.target.value)}
                            >
                              <option value="submitted">Submitted</option>
                              <option value="in_progress">In Progress</option>
                              <option value="resolved">Resolved</option>
                            </select>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

            </div>

          </section>

        ) : (

          <section className="content">
            <div className="dashboard-heading">
              <div>
                <span className="eyebrow">CIVIC KNOWLEDGE ASSISTANT</span>
                <h1>AI Assistant</h1>
                <p>Ask questions about civic issues and complaint guidance.</p>
              </div>
              <Bot size={45} />
            </div>

            <div className="table-card" style={{ padding: "24px" }}>
              <div style={{
                display: "flex",
                alignItems: "center",
                gap: "12px",
                marginBottom: "20px"
              }}>
                <MessageCircle size={24} />
                <div>
                  <h2 style={{ margin: 0 }}>Ask CivicAI</h2>
                  <p style={{ margin: "4px 0 0", color: "#777" }}>
                    Answers are retrieved from the CivicAI knowledge base.
                  </p>
                </div>
              </div>

              <div style={{
                minHeight: "300px",
                maxHeight: "480px",
                overflowY: "auto",
                display: "flex",
                flexDirection: "column",
                gap: "16px",
                padding: "12px",
                background: "#f7f8fa",
                borderRadius: "12px"
              }}>
                {chatMessages.map((item, index) => (
                  <div key={index} style={{
                    alignSelf: item.role === "user" ? "flex-end" : "flex-start",
                    maxWidth: "85%",
                    padding: "14px 16px",
                    borderRadius: "12px",
                    background: item.role === "user" ? "#e3edff" : "#ffffff",
                    border: "1px solid #e5e7eb",
                    whiteSpace: "pre-wrap",
                    lineHeight: 1.6
                  }}>
                    <strong style={{ display: "block", marginBottom: "6px" }}>
                      {item.role === "user" ? "You" : "CivicAI Assistant"}
                    </strong>
                    {item.answer}

                    {item.sources?.length > 0 && (
                      <div style={{
                        marginTop: "12px",
                        paddingTop: "8px",
                        borderTop: "1px solid #eee",
                        fontSize: "12px",
                        color: "#666"
                      }}>
                        <strong>Sources:</strong>
                        {item.sources.map((source, i) => (
                          <div key={i}>{source}</div>
                        ))}
                      </div>
                    )}
                  </div>
                ))}

                {aiLoading && (
                  <div style={{
                    alignSelf: "flex-start",
                    background: "#fff",
                    padding: "12px 16px",
                    borderRadius: "10px"
                  }}>
                    CivicAI is preparing an answer...
                  </div>
                )}
              </div>

              <form
                onSubmit={askAssistant}
                style={{
                  display: "flex",
                  gap: "10px",
                  marginTop: "18px"
                }}
              >
                <input
                  value={question}
                  onChange={e => setQuestion(e.target.value)}
                  placeholder="Ask about potholes, drainage, complaint reporting..."
                  maxLength={1000}
                  minLength={3}
                  required
                  disabled={aiLoading}
                  style={{
                    flex: 1,
                    minWidth: 0,
                    padding: "14px",
                    border: "1px solid #ddd",
                    borderRadius: "8px",
                    fontSize: "14px"
                  }}
                />

                <button
                  type="submit"
                  className="submit-button"
                  disabled={aiLoading || question.trim().length < 3}
                >
                  <Send size={17} />
                  {aiLoading ? "Thinking..." : "Ask"}
                </button>
              </form>

              <p style={{
                fontSize: "12px",
                color: "#777",
                marginTop: "12px"
              }}>
                Note: Answers use retrieved knowledge-base documents.
                Verify official procedures with your local authority.
              </p>
            </div>
          </section>

        )}

      </main>
    </div>
  );
}

export default App;

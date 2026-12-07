import { useEffect, useMemo, useState } from "react";
import {
  Anchor,
  ArrowDown,
  ArrowRight,
  CheckCircle2,
  Clock3,
  Container,
  Globe2,
  LoaderCircle,
  MapPin,
  Route,
  ShieldCheck,
  Ship,
} from "lucide-react";
import {
  getCarriers,
  getHealth,
  resolveCarrier,
  trackContainer,
} from "./services/api.js";

function normalizeContainerId(value) {
  return value.replace(/\s+/g, "").toUpperCase();
}

function formatCarrierTime(value) {
  if (!value) return "Time not reported by carrier";
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value));
}

function App() {
  const [containerId, setContainerId] = useState("");
  const [shippingCompany, setShippingCompany] = useState("");
  const [carriers, setCarriers] = useState([]);
  const [serviceOnline, setServiceOnline] = useState(false);
  const [loadingCarriers, setLoadingCarriers] = useState(true);
  const [tracking, setTracking] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);
  const [preparation, setPreparation] = useState(null);
  const [carrierResolution, setCarrierResolution] = useState(null);
  const [resolutionError, setResolutionError] = useState("");

  useEffect(() => {
    let active = true;

    Promise.all([getHealth(), getCarriers()])
      .then(([health, carrierList]) => {
        if (!active) return;
        setServiceOnline(health.status === "ok");
        setCarriers(carrierList);
      })
      .catch(() => {
        if (active) setServiceOnline(false);
      })
      .finally(() => {
        if (active) setLoadingCarriers(false);
      });

    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    const companyName = shippingCompany.trim();
    if (!companyName || !serviceOnline) {
      setCarrierResolution(null);
      setResolutionError("");
      return undefined;
    }

    let active = true;
    const timeoutId = window.setTimeout(async () => {
      try {
        const resolution = await resolveCarrier(companyName);
        if (active) {
          setCarrierResolution(resolution);
          setResolutionError("");
        }
      } catch (requestError) {
        if (active) setResolutionError(requestError.message);
      }
    }, 300);

    return () => {
      active = false;
      window.clearTimeout(timeoutId);
    };
  }, [shippingCompany, serviceOnline]);

  const normalizedId = useMemo(
    () => normalizeContainerId(containerId),
    [containerId],
  );
  const hasValidShape = /^[A-Z]{3}[UJZ][0-9]{7}$/.test(normalizedId);
  const canTrack =
    serviceOnline && Boolean(shippingCompany.trim()) && !tracking;

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setResult(null);
    setPreparation(null);

    if (!hasValidShape) {
      setError("Enter a 4-letter owner/equipment code followed by 7 digits.");
      return;
    }

    if (!shippingCompany.trim()) {
      setError("Enter a shipping company name.");
      return;
    }

    setTracking(true);
    try {
      const response = await trackContainer(
        normalizedId,
        shippingCompany.trim(),
      );
      if (response.request_status === "prepared") {
        setPreparation(response);
      } else {
        setResult(response);
      }
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setTracking(false);
    }
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <a className="brand" href="#home" aria-label="Harborline home">
          <span className="brand-mark"><Anchor size={20} strokeWidth={2.2} /></span>
          <span>harborline<span className="brand-dot">.</span></span>
        </a>
        <nav className="main-nav" aria-label="Main navigation">
          <a className="nav-active" href="#track">Track</a>
          <a href="#how-it-works">How it works</a>
          <a href="#carriers">Carriers</a>
        </nav>
        <div className="service-state" role="status">
          <span className={`state-dot ${serviceOnline ? "online" : ""}`} />
          {loadingCarriers
            ? "Connecting to service"
            : serviceOnline
              ? "Service online"
              : "Service offline"}
        </div>
      </header>

      <main id="home">
        <section className="hero">
          <div className="hero-copy">
            <div className="eyebrow"><span /> SUPPLY CHAIN VISIBILITY</div>
            <h1>Know where your<br /><span>cargo is going.</span></h1>
            <p className="hero-description">
              One clear view of your container&apos;s journey, using information
              published by its shipping carrier.
            </p>
            <a className="text-link" href="#how-it-works">
              See how it works <ArrowDown size={16} />
            </a>
          </div>

          <div className="hero-art" aria-hidden="true">
            <div className="art-glow" />
            <div className="art-grid" />
            <div className="route-line route-one" />
            <div className="route-line route-two" />
            <div className="route-point point-one"><span /></div>
            <div className="route-point point-two"><span /></div>
            <div className="route-point point-three"><span /></div>
            <div className="map-label label-one"><MapPin size={13} /> ASIA PACIFIC</div>
            <div className="map-label label-two"><MapPin size={13} /> GLOBAL NETWORK</div>
            <div className="ship-illustration"><Ship size={76} strokeWidth={1.1} /></div>
            <div className="art-caption"><span className="caption-line" /> A clearer view across every mile</div>
          </div>
        </section>

        <section className="tracking-section" id="track">
          <div className="section-heading">
            <div>
              <span className="section-kicker">CONTAINER LOOKUP</span>
              <h2>Start tracking</h2>
            </div>
            <span className="secure-note"><ShieldCheck size={15} /> No account required</span>
          </div>

          <form className="tracking-card" onSubmit={handleSubmit}>
            <div className="form-topline">
              <div className="form-icon"><Container size={20} /></div>
              <div>
                <h3>Track a shipment</h3>
                <p>Enter the container number and shipping company.</p>
              </div>
              <span className="form-step">01 <span>/ 01</span></span>
            </div>

            <div className="form-fields">
              <label className="field">
                <span className="field-label">Container ID</span>
                <span className="input-wrap">
                  <Container size={17} />
                  <input
                    autoComplete="off"
                    aria-invalid={containerId.length > 0 && !hasValidShape}
                    maxLength={32}
                    name="containerId"
                    onChange={(event) => {
                      setContainerId(normalizeContainerId(event.target.value));
                      setError("");
                      setResult(null);
                      setPreparation(null);
                    }}
                    placeholder="e.g. ABCU1234560"
                    spellCheck="false"
                    value={containerId}
                  />
                </span>
                <span className={`field-hint ${containerId.length > 0 && !hasValidShape ? "field-hint-error" : ""}`}>
                  {containerId.length > 0 && !hasValidShape
                    ? "Use 3 owner letters, U/J/Z, then 7 digits."
                    : "3 owner letters + U/J/Z + 7 digits"}
                </span>
              </label>

              <label className="field">
                <span className="field-label">Shipping company</span>
                <span className="input-wrap company-input-wrap">
                  <Globe2 size={17} />
                  <input
                    autoComplete="off"
                    className="company-input"
                    list="shipping-company-options"
                    name="shippingCompany"
                    onChange={(event) => {
                      setShippingCompany(event.target.value);
                      setError("");
                      setResult(null);
                      setPreparation(null);
                      setCarrierResolution(null);
                      setResolutionError("");
                    }}
                    placeholder="e.g. Hapag Lloyd"
                    value={shippingCompany}
                  />
                </span>
                <datalist id="shipping-company-options">
                  {carriers.flatMap((carrier) =>
                    [carrier.name, ...carrier.aliases].map((name) => (
                      <option key={`${carrier.id}-${name}`} value={name} />
                    )),
                  )}
                </datalist>
                <span className={`field-hint ${(carrierResolution && !carrierResolution.success) || resolutionError ? "field-hint-error" : ""}`} aria-live="polite">
                  {resolutionError
                    ? resolutionError
                    : carrierResolution
                      ? carrierResolution.success
                        ? `Recognized as ${carrierResolution.carrier_name}.`
                        : carrierResolution.message
                      : "Carrier names are matched automatically; no website URL is needed."}
                </span>
              </label>

              <button className="track-button" disabled={!canTrack} type="submit">
                {tracking ? (
                  <><LoaderCircle className="spin" size={17} /> Checking</>
                ) : (
                  <>Track container <ArrowRight size={17} /></>
                )}
              </button>
            </div>

            {!serviceOnline && !loadingCarriers && (
              <div className="notice notice-error" role="alert">
                <span className="notice-mark">!</span>
                Backend is not reachable. Start the FastAPI server and refresh this page.
              </div>
            )}
            {serviceOnline && carriers.length === 0 && !loadingCarriers && (
              <div className="notice" role="status">
                <Clock3 size={17} />
                Carrier connections are being built. Tracking will be enabled once a real
                carrier workflow has been verified; no sample shipment data is shown.
              </div>
            )}
            {error && <div className="notice notice-error" role="alert">{error}</div>}
            {preparation && (
              <section className="result-card" aria-label="Carrier resolution">
                <div className="result-header">
                  <div>
                    <span className="section-kicker">CARRIER RECOGNIZED</span>
                    <h3>{preparation.carrier_name}</h3>
                  </div>
                  <span className="result-status">Request prepared</span>
                </div>
                <p>{preparation.message}</p>
                {preparation.url_verification_status !== "verified" && (
                  <div className="notice" role="status">
                    The official page restricted automated access during URL verification.
                    No shipment lookup was run.
                  </div>
                )}
              </section>
            )}
            {result && (
              <section className="result-card" aria-label="Tracking result">
                <div className="result-header">
                  <div>
                    <span className="section-kicker">CARRIER RESULT</span>
                    <h3>{result.container_id}</h3>
                  </div>
                  <span className="result-status">
                    <CheckCircle2 size={15} />
                    {result.tracking_status || "Carrier response verified"}
                  </span>
                </div>
                <div className="result-grid">
                  <div><span>Carrier</span><strong>{result.carrier_name}</strong></div>
                  <div><span>Current location</span><strong>{result.current_location || "—"}</strong></div>
                  <div><span>Origin</span><strong>{result.origin_port || "—"}</strong></div>
                  <div><span>Destination</span><strong>{result.destination_port || "—"}</strong></div>
                  <div><span>Vessel / voyage</span><strong>{[result.vessel_name, result.voyage_number].filter(Boolean).join(" / ") || "—"}</strong></div>
                  <div><span>Estimated arrival</span><strong>{formatCarrierTime(result.estimated_arrival)}</strong></div>
                </div>
                {result.tracking_events.length > 0 && (
                  <div className="result-events">
                    <h4>Carrier tracking events</h4>
                    <ol>
                      {result.tracking_events.map((trackingEvent, index) => (
                        <li key={`${trackingEvent.event_name}-${trackingEvent.event_time || index}`}>
                          <span className="event-marker" />
                          <div>
                            <strong>{trackingEvent.event_name}</strong>
                            {trackingEvent.location && <span>{trackingEvent.location}</span>}
                            <time>{formatCarrierTime(trackingEvent.event_time)}</time>
                          </div>
                        </li>
                      ))}
                    </ol>
                  </div>
                )}
                <div className="result-freshness">
                  Retrieved {formatCarrierTime(result.retrieved_at)} · Source: {result.carrier_name}
                </div>
              </section>
            )}
          </form>

          <div className="trust-row">
            <div><CheckCircle2 size={16} /><span>ISO 6346 validation</span></div>
            <div><ShieldCheck size={16} /><span>Carrier-published data</span></div>
            <div><Route size={16} /><span>No guessed milestones</span></div>
          </div>
        </section>

        <section className="how-section" id="how-it-works">
          <div className="how-heading">
            <span className="section-kicker">SIMPLE BY DESIGN</span>
            <h2>From container number<br />to a clearer picture.</h2>
          </div>
          <div className="steps">
            <article className="step-card">
              <span className="step-number">01</span>
              <div className="step-icon"><Container size={19} /></div>
              <h3>Enter your container</h3>
              <p>We check its structure and ISO 6346 check digit before requesting a lookup.</p>
              <ArrowRight className="step-arrow" size={18} />
            </article>
            <article className="step-card">
              <span className="step-number">02</span>
              <div className="step-icon"><Globe2 size={19} /></div>
              <h3>Resolve its carrier</h3>
              <p>Company names are matched to official carrier records without a user-supplied URL.</p>
              <ArrowRight className="step-arrow" size={18} />
            </article>
            <article className="step-card">
              <span className="step-number">03</span>
              <div className="step-icon"><Route size={19} /></div>
              <h3>Review verified updates</h3>
              <p>Shipment details appear only when a live carrier adapter actually retrieves them.</p>
            </article>
          </div>
        </section>

        <section className="carrier-section" id="carriers">
          <div className="carrier-copy">
            <span className="section-kicker">CARRIER COVERAGE</span>
            <h2>Built on trust,<br />not assumptions.</h2>
            <p>
            Carrier names resolve only to configured official domains. Automated
            tracking is enabled only where a carrier workflow is implemented; we
            never make up shipment results.
            </p>
          </div>
          <div className="coverage-card">
            <div className="coverage-icon"><Globe2 size={20} /></div>
            <div className="coverage-count">{carriers.length.toString().padStart(2, "0")}</div>
            <div className="coverage-label">known carriers</div>
            <div className="coverage-divider" />
            <div className="coverage-status">
              <span className={`state-dot ${serviceOnline ? "online" : ""}`} />
              {serviceOnline ? "Registry connected" : "Waiting for backend"}
            </div>
          </div>
        </section>
      </main>

      <footer className="footer">
        <a className="brand footer-brand" href="#home">
          <span className="brand-mark"><Anchor size={17} /></span>
          <span>harborline<span className="brand-dot">.</span></span>
        </a>
        <span className="footer-note">Container visibility, grounded in carrier data.</span>
        <span className="footer-legal">Carrier information availability may vary.</span>
      </footer>
    </div>
  );
}

export default App;

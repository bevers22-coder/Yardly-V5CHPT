import { useEffect, useMemo, useState } from "react";

const fallbackServices = [
  { id: "lawn-care", icon: "✳", name: "Lawn care", description: "Mowing, edging and recurring upkeep", tag: "Everyday essential" },
  { id: "landscaping", icon: "❋", name: "Landscaping", description: "Planting, mulch and outdoor upgrades", tag: "Make it yours" },
  { id: "yard-cleanup", icon: "▧", name: "Yard cleanup", description: "Leaves, branches and seasonal resets", tag: "Fresh start" },
  { id: "snow-removal", icon: "❄", name: "Snow removal", description: "Driveways, paths and walkways", tag: "Seasonal help" },
];

function App() {
  const [zip, setZip] = useState("");
  const [selectedService, setSelectedService] = useState("");
  const [serviceOptions, setServiceOptions] = useState(fallbackServices);
  const [apiStatus, setApiStatus] = useState("checking");
  const [isSearching, setIsSearching] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [darkMode, setDarkMode] = useState(() => {
    try { return window.localStorage.getItem("yardly-theme") === "dark"; }
    catch { return false; }
  });
  const [notice, setNotice] = useState(null);
  const [providerResults, setProviderResults] = useState(null);
  const [selectedProviderProfile, setSelectedProviderProfile] = useState(null);
  const [profileLoading, setProfileLoading] = useState(false);
  const [profileError, setProfileError] = useState("");
  const [providerSearchZip, setProviderSearchZip] = useState("");
  const [providerSearchService, setProviderSearchService] = useState("");
  const [providerForm, setProviderForm] = useState({
    business_name: "", contact_name: "", email: "", phone: "",
    description: "", zip_code: "", service_area_zips: "", service_ids: [], contact_consent: false,
  });
  const [providerSubmitting, setProviderSubmitting] = useState(false);
  const [providerNotice, setProviderNotice] = useState(null);
  const [portalToken, setPortalToken] = useState("");
  const [portalProfile, setPortalProfile] = useState(null);
  const [portalLoading, setPortalLoading] = useState(false);
  const [portalSaving, setPortalSaving] = useState(false);
  const [portalNotice, setPortalNotice] = useState(null);
  const [portalForm, setPortalForm] = useState({ business_name: "", description: "", primary_zip_code: "", additional_zip_codes: "", service_ids: [], availability_note: "", accepting_new_work: true });

  const selectedServiceDetails = useMemo(
    () => serviceOptions.find((service) => service.name === selectedService),
    [serviceOptions, selectedService]
  );

  useEffect(() => {
    try { window.localStorage.setItem("yardly-theme", darkMode ? "dark" : "light"); }
    catch { /* Theme still works when storage is unavailable. */ }
  }, [darkMode]);

  useEffect(() => {
    let cancelled = false;
    fetch("/api/services")
      .then(async (response) => {
        if (!response.ok) throw new Error("Service catalogue unavailable");
        return response.json();
      })
      .then((data) => {
        if (cancelled) return;
        if (Array.isArray(data.services) && data.services.length > 0) {
          setServiceOptions(data.services.map((service) => ({ ...service, description: service.description || service.detail || "" })));
        }
        setApiStatus("online");
      })
      .catch(() => { if (!cancelled) setApiStatus("offline"); });
    return () => { cancelled = true; };
  }, []);

  function focusSearch(service) {
    if (service) setSelectedService(service);
    setNotice(null);
    setProviderResults(null);
    setMenuOpen(false);
    document.getElementById("home-search")?.scrollIntoView({ behavior: "smooth", block: "center" });
    window.setTimeout(() => document.getElementById("zip-search")?.focus(), 350);
  }

  async function handleSearch(event) {
    event.preventDefault();
    if (!selectedServiceDetails) {
      setNotice({ type: "error", title: "Choose a service first", message: "Select the kind of yard help you need, then enter your ZIP code." });
      document.getElementById("services")?.scrollIntoView({ behavior: "smooth", block: "center" });
      return;
    }
    const cleanZip = zip.trim();
    if (!/^\d{5}$/.test(cleanZip)) {
      setNotice({ type: "error", title: "Check your ZIP code", message: "Enter a valid 5-digit ZIP code so we know where you need help." });
      document.getElementById("zip-search")?.focus();
      return;
    }

    setIsSearching(true);
    setNotice(null);
    setProviderResults(null);
    try {
      const response = await fetch("/api/searches", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ service_id: selectedServiceDetails.id, zip_code: cleanZip }),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || "Yardly couldn't save your search.");
      let matches = [];
      try {
        const directoryResponse = await fetch(
          "/api/providers?service_id=" + encodeURIComponent(selectedServiceDetails.id) +
          "&zip_code=" + encodeURIComponent(cleanZip)
        );
        if (directoryResponse.ok) {
          const directoryData = await directoryResponse.json();
          if (Array.isArray(directoryData.providers)) matches = directoryData.providers;
        }
      } catch { /* The saved search remains successful if discovery is temporarily unavailable. */ }
      setProviderResults(matches);
      setProviderSearchZip(cleanZip);
      setProviderSearchService(selectedServiceDetails.name);
      setNotice({
        type: "success",
        title: "Your search was saved",
        message: "We saved your " + selectedServiceDetails.name.toLowerCase() + " search for " + cleanZip + ". " +
          (matches.length ? "Here are the approved professionals currently listed for this area." : "There are no approved professionals listed for this exact service and ZIP code yet."),
      });
    } catch (error) {
      setNotice({
        type: "error",
        title: "Yardly couldn't save your search",
        message: error.message || "Make sure the Yardly API is running, then try again. Your search has not been saved.",
      });
    } finally {
      setIsSearching(false);
    }
  }

  async function openProviderProfile(providerId) {
    if (selectedProviderProfile?.id === providerId) {
      setSelectedProviderProfile(null);
      setProfileError("");
      return;
    }
    setSelectedProviderProfile(null);
    setProfileError("");
    setProfileLoading(true);
    try {
      const response = await fetch("/api/providers/" + encodeURIComponent(providerId));
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || "This profile is unavailable right now.");
      setSelectedProviderProfile(data.provider);
    } catch (error) {
      setProfileError(error.message || "We couldn't load this professional profile.");
    } finally {
      setProfileLoading(false);
    }
  }

  async function loadProfessionalProfile(event) {
    event.preventDefault();
    if (!portalToken.trim()) {
      setPortalNotice({ type: "error", message: "Enter the private access token provided by the Yardly team." });
      return;
    }
    setPortalLoading(true);
    setPortalNotice(null);
    try {
      const response = await fetch("/api/provider/profile", {
        headers: { Authorization: "Bearer " + portalToken.trim() },
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || "We couldn't load your profile.");
      const profile = data.provider;
      setPortalProfile(profile);
      setPortalForm({
        business_name: profile.business_name || "",
        description: profile.description || "",
        primary_zip_code: profile.primary_zip_code || "",
        additional_zip_codes: (profile.service_area_zip_codes || []).filter((zipCode) => zipCode !== profile.primary_zip_code).join(", "),
        service_ids: serviceOptions.filter((service) => (profile.services || []).includes(service.name)).map((service) => service.id),
        availability_note: profile.availability_note || "",
        accepting_new_work: Boolean(profile.accepting_new_work),
      });
      setPortalNotice({ type: "success", message: "Your profile is loaded. You can edit it below." });
    } catch (error) {
      setPortalProfile(null);
      setPortalNotice({ type: "error", message: error.message || "Profile access failed." });
    } finally {
      setPortalLoading(false);
    }
  }

  async function saveProfessionalProfile(event) {
    event.preventDefault();
    setPortalSaving(true);
    setPortalNotice(null);
    try {
      const response = await fetch("/api/provider/profile", {
        method: "PATCH",
        headers: { "Content-Type": "application/json", Authorization: "Bearer " + portalToken.trim() },
        body: JSON.stringify({
          ...portalForm,
          additional_zip_codes: portalForm.additional_zip_codes.split(/[\s,;]+/).filter(Boolean),
        }),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || "We couldn't save your profile.");
      const refreshed = await fetch("/api/provider/profile", { headers: { Authorization: "Bearer " + portalToken.trim() } });
      const refreshedData = await refreshed.json().catch(() => ({}));
      if (refreshed.ok) setPortalProfile(refreshedData.provider);
      setPortalNotice({ type: "success", message: "Your public Yardly profile has been updated." });
    } catch (error) {
      setPortalNotice({ type: "error", message: error.message || "Profile update failed." });
    } finally {
      setPortalSaving(false);
    }
  }

  async function handleProviderApplication(event) {
    event.preventDefault();
    if (providerForm.service_ids.length === 0) {
      setProviderNotice({ type: "error", message: "Choose at least one service you offer." });
      return;
    }
    setProviderSubmitting(true);
    setProviderNotice(null);
    try {
      const response = await fetch("/api/provider-applications", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify((({ service_area_zips, ...details }) => ({
          ...details,
          service_area_zip_codes: service_area_zips.split(/[\s,;]+/).filter(Boolean),
        }))(providerForm)),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || "We couldn't submit your application.");
      setProviderNotice({ type: "success", message: "Application received. Your details are private while the Yardly team reviews your application. Your profile will not appear in homeowner searches until approved." });
      setProviderForm({
        business_name: "", contact_name: "", email: "", phone: "",
        description: "", zip_code: "", service_area_zips: "", service_ids: [], contact_consent: false,
      });
    } catch (error) {
      setProviderNotice({ type: "error", message: error.message || "Please try again when the Yardly API is available." });
    } finally {
      setProviderSubmitting(false);
    }
  }

  function showComingSoon(feature) {
    setNotice({ type: "info", title: feature + " is coming soon", message: "We’re building Yardly in stages. Homeowner accounts, booking and messaging will be introduced as they’re ready." });
    document.getElementById("home-search")?.scrollIntoView({ behavior: "smooth", block: "center" });
    setMenuOpen(false);
  }

  function closeMenu() {
    setMenuOpen(false);
  }

  return (
    <div className={darkMode ? "site-shell dark-theme" : "site-shell"}>
      <a className="skip-link" href="#main-content">Skip to content</a>
      <header className="topbar">
        <a className="brand" href="#top" aria-label="Yardly home" onClick={closeMenu}><span className="brand-mark">y</span><span>yardly<span className="brand-period">.</span></span></a>
        <button className="mobile-menu-button" onClick={() => setMenuOpen(!menuOpen)} aria-label={menuOpen ? "Close navigation" : "Open navigation"} aria-expanded={menuOpen} aria-controls="primary-navigation"><span></span><span></span></button>
        <nav id="primary-navigation" className={menuOpen ? "nav-links nav-open" : "nav-links"} aria-label="Main navigation">
          <a href="#services" onClick={closeMenu}>Services</a>
          <a href="#why-yardly" onClick={closeMenu}>Why Yardly</a>
          <a href="#how-it-works" onClick={closeMenu}>How it works</a>
          <a href="#pros" onClick={closeMenu}>For professionals</a>
        </nav>
        <div className="nav-actions">
          <button className="theme-toggle" onClick={() => setDarkMode(!darkMode)} aria-label={darkMode ? "Switch to light mode" : "Switch to dark mode"} title={darkMode ? "Light mode" : "Dark mode"}>{darkMode ? "☼" : "◐"}</button>
          <button className="login-button" onClick={() => showComingSoon("Accounts")}>Log in</button>
          <button className="nav-cta" onClick={() => focusSearch()}>Get started <span>↗</span></button>
        </div>
      </header>

      <main id="main-content">
        <section className="hero" id="top">
          <div className="hero-copy">
            <div className="eyebrow"><span className="eyebrow-dot"></span> YOUR OUTDOOR TO-DO LIST, HANDLED</div>
            <h1>A better yard<br />starts with <em>Yardly.</em></h1>
            <p className="hero-description">Find the help your outdoor space needs. From the weekly mow to a full backyard refresh, Yardly is being built to make hiring local yard pros feel refreshingly simple.</p>
            <form className="search-card" id="home-search" onSubmit={handleSearch} noValidate aria-label="Start a yard service search">
              <div className="search-icon" aria-hidden="true">⌕</div>
              <label className="search-field" htmlFor="zip-search">
                <span>YOUR ZIP CODE</span>
                <input id="zip-search" value={zip} onChange={(event) => { setZip(event.target.value.replace(/[^0-9]/g, "").slice(0, 5)); setNotice(null); setProviderResults(null); }} placeholder="Enter 5-digit ZIP" inputMode="numeric" autoComplete="postal-code" maxLength={5} aria-describedby="zip-help" />
                <span id="zip-help" className="visually-hidden">Enter five digits. Choose a service below before submitting.</span>
              </label>
              <button type="submit" disabled={isSearching}>{isSearching ? "Saving..." : "Get started"} <span>→</span></button>
            </form>
            {selectedServiceDetails && <div className="selected-service-note"><span>Selected service</span><strong>{selectedServiceDetails.name}</strong><button type="button" onClick={() => { setSelectedService(""); setProviderResults(null); }}>Change</button></div>}
            {notice && <div className={"search-feedback " + notice.type} role={notice.type === "error" ? "alert" : "status"} aria-live="polite"><strong>{notice.title}</strong><span>{notice.message}</span></div>}
            {providerResults && <div className="provider-results" aria-live="polite">
              <div className="provider-results-heading"><strong>Local pros</strong><span>{providerSearchService} · {providerSearchZip}</span></div>
              {providerResults.length === 0 ? <p>No approved pros are listed here yet. If you’re a local professional, you can apply below.</p> : providerResults.map((provider) => (
                <article className="provider-result-card" key={provider.id}>
                  <strong>{provider.business_name}</strong>
                  {provider.description && <p>{provider.description}</p>}
                  <small>{provider.services}</small>
                  <button type="button" className="profile-link" onClick={() => openProviderProfile(provider.id)} aria-expanded={selectedProviderProfile?.id === provider.id}>
                    {selectedProviderProfile?.id === provider.id ? "Hide profile" : "View profile"} <span>↗</span>
                  </button>
                  {selectedProviderProfile?.id === provider.id && (
                    <div className="public-provider-profile">
                      <strong>Services and coverage</strong>
                      <p>{selectedProviderProfile.description || "This professional has not added a business introduction yet."}</p>
                      <div className="profile-service-list">{selectedProviderProfile.services.map((service) => <span key={service}>{service}</span>)}</div>
                      <small>Serving ZIP codes: {selectedProviderProfile.service_area_zip_codes.join(", ")}</small>
                      <div className="profile-availability"><strong>{selectedProviderProfile.accepting_new_work ? "Currently accepting new work" : "Not accepting new work right now"}</strong>{selectedProviderProfile.availability_note && <span>{selectedProviderProfile.availability_note}</span>}</div>
                    </div>
                  )}
                </article>
              ))}
              {profileLoading && <p className="profile-loading" role="status">Loading professional profile...</p>}
              {profileError && <p className="profile-error" role="alert">{profileError}</p>}
            </div>}
            <div className="trust-note"><span className="trust-check">✓</span><span>{apiStatus === "online" ? "Yardly API connected · search saving is available." : apiStatus === "offline" ? "Search preview available · API connection needed to save." : "Connecting to Yardly..."}</span></div>
            <p className="search-disclaimer">No booking or provider contact happens when you submit this early-access search.</p>
          </div>

          <div className="hero-visual" role="img" aria-label="Illustration of a welcoming backyard with a house, lawn and garden">
            <div className="visual-sun"></div><div className="visual-cloud cloud-one"></div><div className="visual-cloud cloud-two"></div>
            <div className="visual-label"><span className="label-spark">✳</span><span><strong>A little more outside.</strong><small>Make room for the good stuff.</small></span></div>
            <div className="yard-scene">
              <div className="back-fence"></div>
              <div className="house"><div className="roof"></div><div className="house-body"><div className="window window-one"></div><div className="window window-two"></div><div className="door"></div></div></div>
              <div className="tree tree-left"><i></i><b></b></div><div className="tree tree-right"><i></i><b></b></div>
              <div className="lawn"></div><div className="garden-bed"></div><div className="path"></div>
              <div className="bush bush-one"></div><div className="bush bush-two"></div>
              <div className="flower flower-one">✿</div><div className="flower flower-two">✿</div><div className="flower flower-three">✿</div><div className="flower flower-four">✿</div>
            </div>
            <div className="floating-note"><span>✦</span><div><strong>Your weekend, back.</strong><small>That’s the Yardly feeling.</small></div></div>
            <div className="visual-caption">A FRESH TAKE ON YARD CARE <span>✳</span></div>
          </div>
          <div className="hero-bottom-note">LESS CHASING. MORE ENJOYING.</div>
        </section>

        <section className="services-section" id="services">
          <div className="section-heading"><div><div className="eyebrow">START WITH WHAT YOU NEED</div><h2>What can we help<br className="desktop-break" /> you <em>take care of?</em></h2></div><p>Choose a service to start your search. We’re building a network that makes it easier to find dependable help for the work around your home.</p></div>
          <div className="service-grid">
            {serviceOptions.map((service, index) => (
              <button type="button" className={selectedService === service.name ? "service-card selected" : "service-card"} key={service.id} aria-pressed={selectedService === service.name} onClick={() => focusSearch(service.name)}>
                <span className="service-topline"><span className="service-icon">{service.icon}</span><span className="service-number">0{index + 1}</span></span>
                <span className="service-tag">{service.tag}</span><strong>{service.name}</strong><small>{service.description}</small><span className="service-arrow" aria-hidden="true">↗</span>
              </button>
            ))}
          </div>
          <div className="services-footnote"><span>✳</span> Start with the job. Yardly will help simplify the rest.</div>
        </section>

        <section className="why-section" id="why-yardly">
          <div className="why-heading"><div className="eyebrow">A LITTLE LESS BACK-AND-FORTH</div><h2>Yard care should fit<br /><em>into your life.</em></h2><p>We’re designing Yardly to make the process clearer for the people who need the work done and the people who do it.</p></div>
          <div className="why-grid">
            <article className="why-card"><span className="why-icon">⌕</span><span className="why-kicker">01 / FOR HOMEOWNERS</span><h3>Start with the job.</h3><p>Describe the kind of outdoor help you’re looking for and the area where you need it.</p></article>
            <article className="why-card"><span className="why-icon">⌂</span><span className="why-kicker">02 / FOR LOCAL PROS</span><h3>Make your work easier to find.</h3><p>Yardly is being built to give independent professionals a place to showcase their services.</p></article>
            <article className="why-card"><span className="why-icon">↗</span><span className="why-kicker">03 / THE BIGGER PICTURE</span><h3>Keep the process clear.</h3><p>Our goal is to bring discovery, communication and the job details into one straightforward experience.</p></article>
          </div>
        </section>

        <section className="how-section" id="how-it-works">
          <div className="how-intro"><div className="eyebrow">A BETTER WAY TO GET IT DONE</div><h2>More time enjoying.<br /><em>Less time coordinating.</em></h2><p>Here’s the experience we’re working toward. The marketplace is still under development, and we’ll make each step available as it’s ready.</p></div>
          <div className="steps">
            <article className="step"><span className="step-number">01</span><div className="step-icon">⌕</div><h3>Tell us what you need</h3><p>Pick a service and share the ZIP code where the work needs to happen.</p></article>
            <article className="step"><span className="step-number">02</span><div className="step-icon">⌂</div><h3>Find the right local pro</h3><p>Browse approved professionals serving your ZIP. Open profiles to compare services, coverage and availability.</p></article>
            <article className="step"><span className="step-number">03</span><div className="step-icon">✳</div><h3>Get the job moving</h3><p>Quotes, scheduling and job updates are planned for a future release.</p></article>
          </div>
        </section>

        <section className="pro-banner" id="pros">
          <div className="pro-copy"><div className="eyebrow">FOR THE PEOPLE WHO GET IT DONE</div><h2>Great work deserves<br /><em>to get noticed.</em></h2><p>Yardly is being built to help independent yard-care professionals meet more customers and grow their business.</p><div className="pro-benefits"><span><b>✓</b> Showcase your services</span><span><b>✓</b> Reach nearby homeowners</span><span><b>✓</b> Grow at your own pace</span></div></div>
          <form className="provider-form" onSubmit={handleProviderApplication}>
            <h3>Apply to join the network</h3>
            <p>Tell us a little about your business. New applications stay private until reviewed.</p>
            <div className="provider-form-grid">
              <label>Business name<input required minLength={2} maxLength={100} value={providerForm.business_name} onChange={(event) => setProviderForm({ ...providerForm, business_name: event.target.value })} /></label>
              <label>Your name<input required minLength={2} maxLength={100} value={providerForm.contact_name} onChange={(event) => setProviderForm({ ...providerForm, contact_name: event.target.value })} /></label>
              <label>Email<input type="email" required maxLength={254} autoComplete="email" value={providerForm.email} onChange={(event) => setProviderForm({ ...providerForm, email: event.target.value })} /></label>
              <label>Phone<input type="tel" required minLength={7} maxLength={25} autoComplete="tel" value={providerForm.phone} onChange={(event) => setProviderForm({ ...providerForm, phone: event.target.value })} /></label>
              <label>Primary ZIP code<input required inputMode="numeric" pattern="[0-9]{5}" maxLength={5} autoComplete="postal-code" value={providerForm.zip_code} onChange={(event) => setProviderForm({ ...providerForm, zip_code: event.target.value.replace(/[^0-9]/g, "").slice(0, 5) })} /></label>
            </div>
            <label className="provider-description-label">Other ZIP codes you serve (optional)<input type="text" maxLength={89} value={providerForm.service_area_zips} onChange={(event) => setProviderForm({ ...providerForm, service_area_zips: event.target.value.replace(/[^0-9,;\s]/g, "") })} placeholder="60564, 60565, 60563" aria-describedby="provider-area-help" /></label>
            <small id="provider-area-help" className="provider-privacy-note">Enter up to 9 additional five-digit ZIP codes, separated by commas or spaces. Your primary ZIP is included automatically.</small>
            <label className="provider-description-label">What work do you do?<textarea maxLength={500} rows={3} value={providerForm.description} onChange={(event) => setProviderForm({ ...providerForm, description: event.target.value })} placeholder="A short introduction to your services and experience." /></label>
            <fieldset className="provider-service-options">
              <legend>Services you offer</legend>
              <div>{serviceOptions.map((service) => <label key={service.id}><input type="checkbox" checked={providerForm.service_ids.includes(service.id)} onChange={(event) => setProviderForm({ ...providerForm, service_ids: event.target.checked ? [...providerForm.service_ids, service.id] : providerForm.service_ids.filter((id) => id !== service.id) })} />{service.name}</label>)}</div>
            </fieldset>
            {providerNotice && <p className={"provider-form-notice " + providerNotice.type} role={providerNotice.type === "error" ? "alert" : "status"}>{providerNotice.message}</p>}
            <label className="provider-consent"><input type="checkbox" required checked={providerForm.contact_consent} onChange={(event) => setProviderForm({ ...providerForm, contact_consent: event.target.checked })} />I agree Yardly may contact me about this application and understand my contact details are stored privately for review.</label>
            <button type="submit" disabled={providerSubmitting}>{providerSubmitting ? "Submitting..." : "Submit application"} <span>↗</span></button>
            <small className="provider-privacy-note">Your contact details are used for application review and are not shown in public provider search. This early-access form is not yet a professional account.</small>
          </form><div className="provider-portal">
            <div className="eyebrow">ALREADY APPROVED?</div>
            <h3>Manage your professional profile</h3>
            <p>Use the private access token provided by the Yardly team. Your token stays in this browser session and is not saved to your device.</p>
            <form className="portal-access-form" onSubmit={loadProfessionalProfile}>
              <label>Professional access token<input type="password" autoComplete="off" value={portalToken} onChange={(event) => { setPortalToken(event.target.value); setPortalProfile(null); }} placeholder="Paste your private access token" /></label>
              <button type="submit" disabled={portalLoading}>{portalLoading ? "Loading..." : "Load my profile"}</button>
            </form>
            {portalNotice && <p className={"portal-notice " + portalNotice.type} role={portalNotice.type === "error" ? "alert" : "status"}>{portalNotice.message}</p>}
            {portalProfile && <form className="portal-edit-form" onSubmit={saveProfessionalProfile}>
              <label>Business name<input required minLength={2} maxLength={100} value={portalForm.business_name} onChange={(event) => setPortalForm({ ...portalForm, business_name: event.target.value })} /></label>
              <label>Business introduction<textarea maxLength={500} rows={3} value={portalForm.description} onChange={(event) => setPortalForm({ ...portalForm, description: event.target.value })} /></label>
              <div className="portal-edit-grid">
                <label>Primary ZIP<input required inputMode="numeric" maxLength={5} pattern="[0-9]{5}" value={portalForm.primary_zip_code} onChange={(event) => setPortalForm({ ...portalForm, primary_zip_code: event.target.value.replace(/[^0-9]/g, "").slice(0, 5) })} /></label>
                <label>Additional ZIP codes<input value={portalForm.additional_zip_codes} onChange={(event) => setPortalForm({ ...portalForm, additional_zip_codes: event.target.value.replace(/[^0-9,;\s]/g, "") })} placeholder="60564, 60565" /></label>
              </div>
              <label>Services offered</label>
              <div className="portal-service-options">{serviceOptions.map((service) => <label key={service.id}><input type="checkbox" checked={portalForm.service_ids.includes(service.id)} onChange={(event) => setPortalForm({ ...portalForm, service_ids: event.target.checked ? [...portalForm.service_ids, service.id] : portalForm.service_ids.filter((id) => id !== service.id) })} />{service.name}</label>)}</div>
              <label>Availability note<input maxLength={240} value={portalForm.availability_note} onChange={(event) => setPortalForm({ ...portalForm, availability_note: event.target.value })} placeholder="Weekdays, 8 AM–5 PM" /></label>
              <label className="portal-accepting"><input type="checkbox" checked={portalForm.accepting_new_work} onChange={(event) => setPortalForm({ ...portalForm, accepting_new_work: event.target.checked })} />I'm currently accepting new work</label>
              <button type="submit" disabled={portalSaving}>{portalSaving ? "Saving..." : "Save profile changes"} <span>↗</span></button>
            </form>}
            <small className="provider-privacy-note">Lost or exposed your token? Contact the Yardly team to revoke it and issue a replacement. This is an early-access profile tool, not a full account login.</small>
          </div><div className="banner-leaf">✳</div>
        </section>

        <section className="faq-section" aria-labelledby="faq-title">
          <div><div className="eyebrow">GOOD TO KNOW</div><h2 id="faq-title">A few things<br /><em>before you start.</em></h2></div>
          <div className="faq-list">
            <article><h3>Can I book a yard-care professional today?</h3><p>Not yet. Yardly is in active development. The current search form saves your service and ZIP code, but it does not contact providers or create a booking.</p></article>
            <article><h3>What happens to my search?</h3><p>It is saved in the development database so we can test the early search flow. It is not a confirmed service request.</p></article>
            <article><h3>Can professionals apply?</h3><p>Yes. Professionals can apply for review. Once approved, they can receive a private access token to update their public profile and availability. Full email/password accounts and booking tools are still being built.</p></article>
          </div>
        </section>
      </main>

      <footer><a className="brand footer-brand" href="#top"><span className="brand-mark">y</span><span>yardly<span className="brand-period">.</span></span></a><span>Made for the love of outside.</span><span>Early build · © {new Date().getFullYear()} Yardly</span></footer>
    </div>
  );
}

export default App;

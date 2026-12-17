import { useEffect, useMemo, useState } from "react";

const fallbackServices = [
  { id: "lawn-care", icon: "✳", name: "Lawn care", description: "Mowing, edging and recurring upkeep", tag: "Everyday essential" },
  { id: "landscaping", icon: "❋", name: "Landscaping", description: "Planting, mulch and outdoor upgrades", tag: "Make it yours" },
  { id: "yard-cleanup", icon: "▧", name: "Yard cleanup", description: "Leaves, branches and seasonal resets", tag: "Fresh start" },
  { id: "snow-removal", icon: "❄", name: "Snow removal", description: "Driveways, paths and walkways", tag: "Seasonal help" },
];

function App() {
  const [zip, setZip] = useState("");
  const [projectDetails, setProjectDetails] = useState("");
  const [timeframe, setTimeframe] = useState("flexible");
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
  const [matches, setMatches] = useState([]);
  const [proForm, setProForm] = useState({ contact_name: "", business_name: "", email: "", service_id: "lawn-care", zip_code: "", description: "" });
  const [proSubmitting, setProSubmitting] = useState(false);
  const [proNotice, setProNotice] = useState(null);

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
    try {
      const response = await fetch("/api/searches", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ service_id: selectedServiceDetails.id, zip_code: cleanZip, project_details: projectDetails.trim(), timeframe }),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || "Yardly couldn't save your search.");
      setMatches(Array.isArray(data.professionals) ? data.professionals : []);
      setNotice({
        type: "success",
        title: "Your search was saved",
        message: "We saved your " + selectedServiceDetails.name.toLowerCase() + " request draft for " + cleanZip + (timeframe !== "flexible" ? " (" + timeframe.replaceAll("-", " ") + ")" : "") + ". " + (data.professionals?.length ? data.professionals.length + " early-access profile(s) matched; these businesses are not verified and have not been contacted." : "No early-access profiles match this exact ZIP and service yet."),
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

  async function handleProfessionalSubmit(event) {
    event.preventDefault();
    setProSubmitting(true);
    setProNotice(null);
    try {
      const response = await fetch("/api/professionals", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(proForm),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || "Yardly couldn't save your profile.");
      setProNotice({ type: "success", message: data.message });
      setProForm({ contact_name: "", business_name: "", email: "", service_id: "lawn-care", zip_code: "", description: "" });
    } catch (error) {
      setProNotice({ type: "error", message: error.message || "Please try again." });
    } finally {
      setProSubmitting(false);
    }
  }

  function showComingSoon(feature) {
    setNotice({ type: "info", title: feature + " is coming soon", message: "We’re building Yardly in stages. Secure accounts, verified provider matching and booking tools will be introduced as they’re ready." });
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
                <input id="zip-search" value={zip} onChange={(event) => { setZip(event.target.value.replace(/[^0-9]/g, "").slice(0, 5)); setNotice(null); }} placeholder="Enter 5-digit ZIP" inputMode="numeric" autoComplete="postal-code" maxLength={5} aria-describedby="zip-help" />
                <span id="zip-help" className="visually-hidden">Enter five digits. Choose a service below before submitting.</span>
              </label>
              <button type="submit" disabled={isSearching}>{isSearching ? "Saving..." : "Get started"} <span>→</span></button>
            </form>
            <details className="request-details">
              <summary>Add a few project details <span>Optional · helps shape your request</span></summary>
              <div className="request-details-fields">
                <label htmlFor="project-details">What would you like help with?</label>
                <textarea id="project-details" value={projectDetails} maxLength={500} onChange={(event) => setProjectDetails(event.target.value)} placeholder="For example: mow the front and back lawn, trim the edges, and haul away clippings." />
                <div className="request-details-bottom">
                  <label htmlFor="project-timeframe">When do you need it?</label>
                  <select id="project-timeframe" value={timeframe} onChange={(event) => setTimeframe(event.target.value)}>
                    <option value="flexible">I'm flexible</option>
                    <option value="this-week">This week</option>
                    <option value="next-week">Next week</option>
                    <option value="this-month">This month</option>
                    <option value="planning-ahead">Just planning ahead</option>
                  </select>
                  <span>{projectDetails.length}/500</span>
                </div>
              </div>
            </details>
            {selectedServiceDetails && <div className="selected-service-note"><span>Selected service</span><strong>{selectedServiceDetails.name}</strong><button type="button" onClick={() => setSelectedService("")}>Change</button></div>}
            {notice && <div className={"search-feedback " + notice.type} role="status" aria-live="polite"><strong>{notice.title}</strong><span>{notice.message}</span></div>}
            <div className="trust-note"><span className="trust-check">✓</span><span>{apiStatus === "online" ? "Yardly marketplace connected." : apiStatus === "offline" ? "Search preview available · API connection needed to save." : "Connecting to Yardly..."}</span></div>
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
            <article className="step"><span className="step-number">02</span><div className="step-icon">⌂</div><h3>Find the right local pro</h3><p>Early-access profiles can appear for exact ZIP and service matches. Listings are not verified.</p></article>
            <article className="step"><span className="step-number">03</span><div className="step-icon">✳</div><h3>Get the job moving</h3><p>Quotes, scheduling and job updates are planned for a future release.</p></article>
          </div>
        </section>

        <section className="pro-banner" id="pros">
          <div className="pro-copy"><div className="eyebrow">FOR THE PEOPLE WHO GET IT DONE</div><h2>Great work deserves<br /><em>to get noticed.</em></h2><p>Yardly is being built to help independent yard-care professionals meet more customers and grow their business.</p><div className="pro-benefits"><span><b>✓</b> Showcase your services</span><span><b>✓</b> Reach nearby homeowners</span><span><b>✓</b> Grow at your own pace</span></div></div>
          <div className="pro-signup-panel">
            <h3>Join the early-access directory</h3>
            <p>Create a preview listing for the service and ZIP code you work in. Your email stays private; your business name, service area and description appear in matching previews.</p>
            <form className="pro-signup-form" onSubmit={handleProfessionalSubmit}>
              <label>Your name<input required minLength={2} maxLength={80} value={proForm.contact_name} onChange={(e) => setProForm({...proForm, contact_name:e.target.value})} /></label>
              <label>Business name<input required minLength={2} maxLength={100} value={proForm.business_name} onChange={(e) => setProForm({...proForm, business_name:e.target.value})} /></label>
              <label>Email (kept private)<input required type="email" value={proForm.email} onChange={(e) => setProForm({...proForm, email:e.target.value})} /></label>
              <label>Service<select value={proForm.service_id} onChange={(e) => setProForm({...proForm, service_id:e.target.value})}>{serviceOptions.map((service) => <option key={service.id} value={service.id}>{service.name}</option>)}</select></label>
              <label>ZIP code<input required inputMode="numeric" pattern="[0-9]{5}" maxLength={5} value={proForm.zip_code} onChange={(e) => setProForm({...proForm, zip_code:e.target.value.replace(/[^0-9]/g,"").slice(0,5)})} /></label>
              <label className="pro-description-field">Short description<textarea maxLength={500} value={proForm.description} onChange={(e) => setProForm({...proForm, description:e.target.value})} placeholder="What services do you offer?" /></label>
              <button type="submit" disabled={proSubmitting}>{proSubmitting ? "Saving profile..." : "Create preview profile"} <span>↗</span></button>
            </form>
            {proNotice && <p className={"pro-form-notice " + proNotice.type} role="status">{proNotice.message}</p>}
            <small>Preview profiles are not verified. Do not submit sensitive personal information.</small>
          </div><div className="banner-leaf">✳</div>
        </section>

        {matches.length > 0 && <section className="matches-section" aria-live="polite">
          <div className="eyebrow">EARLY-ACCESS DIRECTORY</div><h2>Profiles in your area</h2>
          <p className="matches-disclaimer">Preview listings only. These businesses have not been screened or verified, and Yardly has not contacted them.</p>
          <div className="matches-grid">{matches.map((profile) => <article className="match-card" key={profile.id}><span className="match-service">LOCAL PROFILE</span><h3>{profile.business_name}</h3><p>{profile.description || "Professional service listing"}</p><small>{profile.zip_code} · Exact ZIP match</small></article>)}</div>
        </section>}

        <section className="faq-section" aria-labelledby="faq-title">
          <div><div className="eyebrow">GOOD TO KNOW</div><h2 id="faq-title">A few things<br /><em>before you start.</em></h2></div>
          <div className="faq-list">
            <article><h3>Can I book a yard-care professional today?</h3><p>Not yet. Yardly can show self-submitted preview profiles for an exact ZIP and service match, but listings are not verified. Searches do not contact providers or create a booking.</p></article>
            <article><h3>What happens to my search?</h3><p>It is saved in the development database so we can test the early search flow. It is not a confirmed service request.</p></article>
            <article><h3>Are professional accounts open?</h3><p>Early-access professional profiles are available as unverified preview listings. Secure accounts, profile ownership, verification and booking are still in development.</p></article>
          </div>
        </section>
      </main>

      <footer><a className="brand footer-brand" href="#top"><span className="brand-mark">y</span><span>yardly<span className="brand-period">.</span></span></a><span>Made for the love of outside.</span><span>Early build · © {new Date().getFullYear()} Yardly</span></footer>
    </div>
  );
}

export default App;

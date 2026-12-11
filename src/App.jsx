import { useEffect, useState } from "react";

const services = [
  { id: "lawn-care", icon: "✳", name: "Lawn care", detail: "Mowing, edging and recurring upkeep", tag: "Everyday essential" },
  { id: "landscaping", icon: "❋", name: "Landscaping", detail: "Planting, mulch and outdoor upgrades", tag: "Make it yours" },
  { id: "yard-cleanup", icon: "▧", name: "Yard cleanup", detail: "Leaves, branches and seasonal resets", tag: "Fresh start" },
  { id: "snow-removal", icon: "❄", name: "Snow removal", detail: "Driveways, paths and walkways", tag: "Seasonal help" },
];

function App() {
  const [zip, setZip] = useState("");
  const [selectedService, setSelectedService] = useState("");
  const [serviceOptions, setServiceOptions] = useState(services);
  const [apiStatus, setApiStatus] = useState("checking");
  const [isSearching, setIsSearching] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [darkMode, setDarkMode] = useState(() => {
    try { return window.localStorage.getItem("yardly-theme") === "dark"; }
    catch { return false; }
  });
  const [notice, setNotice] = useState(null);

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
        if (Array.isArray(data.services) && data.services.length > 0) setServiceOptions(data.services.map((service) => ({ ...service, detail: service.description })));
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
    if (!selectedService) {
      setNotice({ type: "error", title: "Choose a service first", message: "Select the kind of yard help you need, then enter your ZIP code." });
      document.getElementById("services")?.scrollIntoView({ behavior: "smooth", block: "center" });
      return;
    }
    if (!/^\\d{5}$/.test(zip.trim())) {
      setNotice({ type: "error", title: "Check your ZIP code", message: "Enter a valid 5-digit ZIP code so we know where you need help." });
      document.getElementById("zip-search")?.focus();
      return;
    }

    const service = serviceOptions.find((item) => item.name === selectedService);
    if (!service) {
      setNotice({ type: "error", title: "Choose your service again", message: "That service is no longer available. Please select it again." });
      return;
    }

    setIsSearching(true);
    setNotice(null);
    try {
      const response = await fetch("/api/searches", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ service_id: service.id, zip_code: zip.trim() }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Yardly couldn't save your search.");
      setNotice({
        type: "success",
        title: "Your search was saved",
        message: `We saved your ${service.name.toLowerCase()} search for ${zip.trim()}. Provider matching is still being built, so no professionals have been contacted.`,
      });
    } catch {
      setNotice({
        type: "error",
        title: "Yardly couldn't save your search",
        message: "Make sure the Yardly API is running in your Codespace, then try again. Your search has not been saved.",
      });
    } finally {
      setIsSearching(false);
    }
  }

  function showComingSoon(feature) {
    setNotice({ type: "info", title: `${feature} is coming soon`, message: "We’re building Yardly in stages. The marketplace, accounts and booking tools will be introduced as they’re ready." });
    document.getElementById("home-search")?.scrollIntoView({ behavior: "smooth", block: "center" });
    setMenuOpen(false);
  }

  return (
    <div className={darkMode ? "site-shell dark-theme" : "site-shell"}>
      <header className="topbar">
        <a className="brand" href="#top" aria-label="Yardly home"><span className="brand-mark">y</span><span>yardly<span className="brand-period">.</span></span></a>
        <button className="mobile-menu-button" onClick={() => setMenuOpen(!menuOpen)} aria-label="Toggle navigation" aria-expanded={menuOpen}><span></span><span></span></button>
        <nav className={menuOpen ? "nav-links nav-open" : "nav-links"} aria-label="Main navigation">
          <a href="#services" onClick={() => setMenuOpen(false)}>Services</a>
          <a href="#how-it-works" onClick={() => setMenuOpen(false)}>How it works</a>
          <a href="#pros" onClick={() => setMenuOpen(false)}>For professionals</a>
        </nav>
        <div className="nav-actions">
          <button className="theme-toggle" onClick={() => setDarkMode(!darkMode)} aria-label={darkMode ? "Switch to light mode" : "Switch to dark mode"} title={darkMode ? "Light mode" : "Dark mode"}>{darkMode ? "☼" : "◐"}</button>
          <button className="login-button" onClick={() => showComingSoon("Accounts")}>Log in</button>
          <button className="nav-cta" onClick={() => focusSearch()}>Get started <span>↗</span></button>
        </div>
      </header>

      <main id="top">
        <section className="hero">
          <div className="hero-copy">
            <div className="eyebrow"><span className="eyebrow-dot"></span> YOUR OUTDOOR TO-DO LIST, HANDLED</div>
            <h1>A better yard<br />starts with <em>Yardly.</em></h1>
            <p className="hero-description">Find the help your outdoor space needs. From the weekly mow to a full backyard refresh, Yardly is being built to make hiring local yard pros feel refreshingly simple.</p>
            <form className="search-card" id="home-search" onSubmit={handleSearch} noValidate>
              <div className="search-icon" aria-hidden="true">⌕</div>
              <label className="search-field" htmlFor="zip-search">
                <span>YOUR ZIP CODE</span>
                <input id="zip-search" value={zip} onChange={(event) => { setZip(event.target.value.replace(/[^0-9]/g, "").slice(0, 5)); setNotice(null); }} placeholder="Enter 5-digit ZIP" inputMode="numeric" autoComplete="postal-code" maxLength={5} />
              </label>
              <button type="submit" disabled={isSearching}>{isSearching ? "Saving..." : "Get started"} <span>→</span></button>
            </form>
            {selectedService && <div className="selected-service-note"><span>Selected service</span><strong>{selectedService}</strong><button type="button" onClick={() => setSelectedService("")}>Change</button></div>}
            {notice && <div className={`search-feedback ${notice.type}`} role="status"><strong>{notice.title}</strong><span>{notice.message}</span></div>}
            <div className="trust-note"><span className="trust-check">✓</span><span>{apiStatus === "online" ? "Yardly marketplace connected." : apiStatus === "offline" ? "Start the Yardly API to save your search." : "Connecting to Yardly..."}</span></div>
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
              <button type="button" className={selectedService === service.name ? "service-card selected" : "service-card"} key={service.name} aria-pressed={selectedService === service.name} onClick={() => focusSearch(service.name)}>
                <span className="service-topline"><span className="service-icon">{service.icon}</span><span className="service-number">0{index + 1}</span></span>
                <span className="service-tag">{service.tag}</span><strong>{service.name}</strong><small>{service.detail}</small><span className="service-arrow">↗</span>
              </button>
            ))}
          </div>
          <div className="services-footnote"><span>✳</span> Start with the job. Yardly will help simplify the rest.</div>
        </section>

        <section className="how-section" id="how-it-works">
          <div className="how-intro"><div className="eyebrow">A BETTER WAY TO GET IT DONE</div><h2>More time enjoying.<br /><em>Less time coordinating.</em></h2><p>Yardly is designed around one simple idea: finding and working with a local yard-care professional shouldn’t take more effort than the job itself.</p></div>
          <div className="steps">
            <article className="step"><span className="step-number">01</span><div className="step-icon">⌕</div><h3>Tell us what you need</h3><p>Pick a service and share the ZIP code where the work needs to happen.</p></article>
            <article className="step"><span className="step-number">02</span><div className="step-icon">⌂</div><h3>Connect with a local pro</h3><p>Yardly is being built to help you discover professionals in your area.</p></article>
            <article className="step"><span className="step-number">03</span><div className="step-icon">✳</div><h3>Get back to your day</h3><p>Spend less time organizing yard work and more time enjoying your space.</p></article>
          </div>
        </section>

        <section className="pro-banner" id="pros">
          <div className="pro-copy"><div className="eyebrow">FOR THE PEOPLE WHO GET IT DONE</div><h2>Great work deserves<br /><em>to get noticed.</em></h2><p>Yardly is being built to help independent yard-care professionals meet more customers and grow their business.</p></div>
          <button onClick={() => showComingSoon("Professional sign-up")}>I’m a yard pro <span>↗</span></button><div className="banner-leaf">✳</div>
        </section>
      </main>

      <footer><a className="brand footer-brand" href="#top"><span className="brand-mark">y</span><span>yardly<span className="brand-period">.</span></span></a><span>Made for the love of outside.</span><span>© {new Date().getFullYear()} Yardly</span></footer>
    </div>
  );
}

export default App;

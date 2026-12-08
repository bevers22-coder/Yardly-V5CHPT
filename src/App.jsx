import { useState } from "react";

const services = [
  { icon: "✳", name: "Lawn care", detail: "Mowing, edging and regular upkeep", tag: "Most popular" },
  { icon: "❋", name: "Landscaping", detail: "Planting, mulch and outdoor design", tag: "Make it yours" },
  { icon: "▧", name: "Yard cleanup", detail: "Leaves, branches and seasonal resets", tag: "Fresh start" },
  { icon: "❄", name: "Snow removal", detail: "Driveways, paths and walkways", tag: "In season" },
];

function App() {
  const [zip, setZip] = useState("");
  const [selectedService, setSelectedService] = useState("");
  const [menuOpen, setMenuOpen] = useState(false);
  const [darkMode, setDarkMode] = useState(false);
  const [notice, setNotice] = useState("");

  function focusSearch(service = selectedService) {
    if (service) setSelectedService(service);
    document.getElementById("zip-search")?.focus();
    document.getElementById("home-search")?.scrollIntoView({ behavior: "smooth", block: "center" });
    setMenuOpen(false);
  }

  function handleSearch(event) {
    event.preventDefault();
    if (!/^\d{5}$/.test(zip.trim())) {
      setNotice("Enter a valid 5-digit ZIP code to get started.");
      return;
    }
    const serviceMessage = selectedService ? " You selected " + selectedService.toLowerCase() + "." : "";
    setNotice("Thanks! Yardly is getting ready to serve " + zip.trim() + "." + serviceMessage + " Local provider search is coming next.");
  }

  return (
    <div className={darkMode ? "site-shell dark-theme" : "site-shell"}>
      <header className="topbar">
        <a className="brand" href="#top" aria-label="Yardly home"><span className="brand-mark">y</span><span>yardly<span className="brand-period">.</span></span></a>
        <button className="mobile-menu-button" onClick={() => setMenuOpen(!menuOpen)} aria-label="Toggle navigation" aria-expanded={menuOpen}><span></span><span></span></button>
        <nav className={menuOpen ? "nav-links nav-open" : "nav-links"}>
          <a href="#services" onClick={() => setMenuOpen(false)}>Services</a>
          <a href="#how-it-works" onClick={() => setMenuOpen(false)}>How it works</a>
          <a href="#pros" onClick={() => setMenuOpen(false)}>For pros</a>
        </nav>
        <div className="nav-actions">
          <button className="theme-toggle" onClick={() => setDarkMode(!darkMode)} aria-label={darkMode ? "Switch to light mode" : "Switch to dark mode"} title={darkMode ? "Light mode" : "Dark mode"}>{darkMode ? "☼" : "◐"}</button>
          <button className="login-button" onClick={() => setNotice("Accounts are on our roadmap. Check back soon!")}>Log in</button>
          <button className="nav-cta" onClick={() => focusSearch()}>Get started <span>↗</span></button>
        </div>
      </header>
      <main id="top">
        <section className="hero">
          <div className="hero-copy">
            <div className="eyebrow"><span className="eyebrow-dot"></span> YOUR OUTDOOR TO-DO LIST, HANDLED</div>
            <h1>A better yard<br />starts with <em>Yardly.</em></h1>
            <p className="hero-description">The right local help for the outside of your home. From the weekly mow to the big backyard refresh, make more room for the things you love.</p>
            <form className="search-card" id="home-search" onSubmit={handleSearch}>
              <div className="search-icon">⌕</div>
              <label className="search-field" htmlFor="zip-search"><span>WHERE DO YOU NEED A HAND?</span><input id="zip-search" value={zip} onChange={(event) => { setZip(event.target.value.replace(/[^0-9]/g, "").slice(0, 5)); setNotice(""); }} placeholder="Enter ZIP code" inputMode="numeric" autoComplete="postal-code" maxLength={5} /></label>
              <button type="submit">Find help <span>→</span></button>
            </form>
            {notice && <p className="search-notice" role="status">{notice}</p>}
            <div className="trust-note"><span className="trust-check">✓</span><span>Made for homeowners. Built for local pros.</span></div>
          </div>
          <div className="hero-visual" aria-label="Illustration of a welcoming backyard">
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
            <div className="floating-note"><span>✦</span><div><strong>Your weekend, back.</strong><small>That's the Yardly feeling.</small></div></div>
            <div className="visual-caption">A FRESH TAKE ON YARD CARE <span>✳</span></div>
          </div>
          <div className="hero-bottom-note">LESS CHASING. MORE ENJOYING.</div>
        </section>
        <section className="services-section" id="services">
          <div className="section-heading"><div><div className="eyebrow">A GOOD PLACE TO START</div><h2>What can we help<br className="desktop-break" /> you <em>grow?</em></h2></div><p>Big project or little upkeep, find the kind of help that makes home feel even more like yours.</p></div>
          <div className="service-grid">
            {services.map((service, index) => (
              <button className={selectedService === service.name ? "service-card selected" : "service-card"} key={service.name} onClick={() => { setSelectedService(service.name); focusSearch(service.name); }}>
                <span className="service-topline"><span className="service-icon">{service.icon}</span><span className="service-number">0{index + 1}</span></span>
                <span className="service-tag">{service.tag}</span><strong>{service.name}</strong><small>{service.detail}</small><span className="service-arrow">↗</span>
              </button>
            ))}
          </div>
          <div className="services-footnote"><span>✳</span> More ways to care for your outdoor space are on the way.</div>
        </section>
        <section className="how-section" id="how-it-works">
          <div className="how-intro"><div className="eyebrow">NO HASSLE. JUST YARDLY.</div><h2>Less time managing.<br /><em>More time outside.</em></h2><p>Getting your yard in shape should feel simple. We're building a better way to connect homeowners with the people who get it done.</p></div>
          <div className="steps">
            <article className="step"><span className="step-number">01</span><div className="step-icon">⌕</div><h3>Share what you need</h3><p>Choose a service and tell us a little about your outdoor project.</p></article>
            <article className="step"><span className="step-number">02</span><div className="step-icon">⌂</div><h3>Find your local pro</h3><p>Discover nearby independent professionals for the job.</p></article>
            <article className="step"><span className="step-number">03</span><div className="step-icon">✳</div><h3>Enjoy the difference</h3><p>Get your outdoor space back and spend more time enjoying it.</p></article>
          </div>
        </section>
        <section className="pro-banner" id="pros">
          <div className="pro-copy"><div className="eyebrow">GOOD WORK DESERVES TO BE FOUND</div><h2>Good at what you do?<br /><em>Grow with Yardly.</em></h2><p>Meet more local customers, spend less time chasing leads, and focus on doing great work.</p></div>
          <button onClick={() => setNotice("Professional accounts are coming soon. We're building Yardly with local service pros in mind.")}>I’m a yard pro <span>↗</span></button><div className="banner-leaf">✳</div>
        </section>
      </main>
      <footer><a className="brand footer-brand" href="#top"><span className="brand-mark">y</span><span>yardly<span className="brand-period">.</span></span></a><span>Made for the love of outside.</span><span>© {new Date().getFullYear()} Yardly</span></footer>
    </div>
  );
}

export default App;

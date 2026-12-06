import { useState } from "react";

const services = [
  { icon: "✂", name: "Lawn care", detail: "Mowing, edging & routine upkeep", tag: "Popular" },
  { icon: "✿", name: "Landscaping", detail: "Planting, mulch & garden design", tag: "Make it yours" },
  { icon: "▤", name: "Yard cleanup", detail: "Leaves, branches & seasonal cleanup", tag: "Fresh start" },
  { icon: "❄", name: "Snow removal", detail: "Clear paths, driveways & walkways", tag: "Seasonal" },
];

function App() {
  const [zip, setZip] = useState("");
  const [menuOpen, setMenuOpen] = useState(false);

  function handleSearch(event) {
    event.preventDefault();
    if (!zip.trim()) return;
    alert("Local service search is coming soon. We saved your ZIP code: " + zip);
  }

  return (
    <div className="site-shell">
      <header className="topbar">
        <a className="brand" href="#" aria-label="Yardly home">
          <span className="brand-mark">y</span>
          <span>yardly<span className="brand-period">.</span></span>
        </a>
        <button className="mobile-menu-button" onClick={() => setMenuOpen(!menuOpen)} aria-label="Toggle menu">
          <span></span><span></span>
        </button>
        <nav className={menuOpen ? "nav-links nav-open" : "nav-links"}>
          <a href="#services" onClick={() => setMenuOpen(false)}>Explore services</a>
          <a href="#how-it-works" onClick={() => setMenuOpen(false)}>How it works</a>
          <a href="#pros" onClick={() => setMenuOpen(false)}>For professionals</a>
        </nav>
        <div className="nav-actions">
          <button className="login-button" onClick={() => alert("Account sign-in is coming soon.")}>Log in</button>
          <button className="nav-cta" onClick={() => document.getElementById("search")?.focus()}>Get started <span>↗</span></button>
        </div>
      </header>

      <main>
        <section className="hero">
          <div className="hero-copy">
            <div className="eyebrow"><span className="eyebrow-dot"></span> YOUR OUTDOOR TO-DO LIST, HANDLED</div>
            <h1>Your yard.<br /><em>Our people.</em><br />All taken care of.</h1>
            <p className="hero-description">From a quick mow to a complete backyard refresh, find local help to make your outdoor space feel like yours again.</p>
            <form className="search-card" onSubmit={handleSearch}>
              <div className="search-icon">⌕</div>
              <label className="search-field">
                <span>Where do you need a hand?</span>
                <input id="search" value={zip} onChange={(event) => setZip(event.target.value)} placeholder="Enter your ZIP code" inputMode="numeric" maxLength={10} />
              </label>
              <button type="submit">Find help <span>→</span></button>
            </form>
            <div className="trust-note"><span className="avatar-stack"><i>J</i><i>M</i><i>A</i></span><span>Good neighbors. Great yards. <strong>That’s Yardly.</strong></span></div>
          </div>
          <div className="hero-visual" aria-label="Illustration of a cared-for backyard">
            <div className="sun"></div>
            <div className="visual-label"><span className="label-spark">✳</span><span><strong>A little more outside.</strong><small>Make room for the good stuff.</small></span></div>
            <div className="yard-scene">
              <div className="fence fence-one"></div><div className="fence fence-two"></div>
              <div className="house"><div className="roof"></div><div className="house-body"><div className="window"></div><div className="door"></div></div></div>
              <div className="tree tree-left"><i></i><b></b></div><div className="tree tree-right"><i></i><b></b></div>
              <div className="bush bush-one"></div><div className="bush bush-two"></div>
              <div className="lawn"></div><div className="path"></div>
              <div className="flower flower-one">✿</div><div className="flower flower-two">✿</div><div className="flower flower-three">✿</div>
            </div>
            <div className="floating-note"><span>✦</span><div><strong>Weekend plans?</strong><small>Now you can keep them.</small></div></div>
          </div>
          <div className="hero-bottom-note">LESS CHASING. MORE ENJOYING.</div>
        </section>

        <section className="services-section" id="services">
          <div className="section-heading">
            <div><div className="eyebrow">A GOOD PLACE TO START</div><h2>What can we help<br className="desktop-break" /> you <em>grow?</em></h2></div>
            <p>Whatever your outdoor space needs, there’s someone nearby who can help make it happen.</p>
          </div>
          <div className="service-grid">
            {services.map((service) => (
              <button className="service-card" key={service.name} onClick={() => document.getElementById("search")?.focus()}>
                <span className="service-icon">{service.icon}</span>
                <span className="service-tag">{service.tag}</span>
                <strong>{service.name}</strong>
                <small>{service.detail}</small>
                <span className="service-arrow">↗</span>
              </button>
            ))}
          </div>
        </section>

        <section className="how-section" id="how-it-works">
          <div className="how-intro"><div className="eyebrow">NO HASSLE. JUST YARDLY.</div><h2>Good help is<br />closer than you <em>think.</em></h2><p>Getting your yard in shape shouldn’t take a whole afternoon of planning.</p></div>
          <div className="steps">
            <article className="step"><span>01</span><div className="step-icon">⌕</div><h3>Tell us what you need</h3><p>Choose a service and share a few details about your yard.</p></article>
            <article className="step"><span>02</span><div className="step-icon">⌂</div><h3>Meet your local pros</h3><p>Find people nearby who are ready to get to work.</p></article>
            <article className="step"><span>03</span><div className="step-icon">✳</div><h3>Get back to enjoying it</h3><p>Spend less time on the to-do list and more time outside.</p></article>
          </div>
        </section>

        <section className="pro-banner" id="pros"><div><div className="eyebrow">GROW WITH YARDLY</div><h2>Good at what you do?<br /><em>Let’s get you growing.</em></h2><p>Connect with local customers and spend more time doing the work you love.</p></div><button onClick={() => alert("Professional sign-up is coming soon.")}>I’m a yard pro <span>↗</span></button><div className="banner-leaf">✳</div></section>
      </main>

      <footer><a className="brand footer-brand" href="#"><span className="brand-mark">y</span><span>yardly<span className="brand-period">.</span></span></a><span>Made for the love of outside.</span><span>© {new Date().getFullYear()} Yardly</span></footer>
    </div>
  );
}

export default App;
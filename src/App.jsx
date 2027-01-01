import { useMemo, useState } from "react";

const categories = [
  { id: "yard", name: "Yard work", icon: "🌿", tone: "sage", description: "Mowing, weeding & yard tidy-ups" },
  { id: "clean", name: "Outdoor cleanup", icon: "🧹", tone: "peach", description: "Leaves, patios & outdoor spaces" },
  { id: "pets", name: "Pet help", icon: "🐾", tone: "lavender", description: "Dog walking & pet check-ins" },
  { id: "home", name: "Around the home", icon: "🏡", tone: "blue", description: "Simple household tasks" },
  { id: "seasonal", name: "Seasonal help", icon: "☀️", tone: "yellow", description: "Seasonal neighborhood jobs" },
  { id: "other", name: "Other tasks", icon: "✨", tone: "rose", description: "Helpful jobs close to home" },
];

const sampleJobs = [
  { id: 1, title: "Help tidy up the backyard", category: "yard", pay: "$25", duration: "About 1 hour", distance: "Neighborhood example", icon: "🌱", tone: "sage", description: "Help rake leaves, gather small branches and leave the yard looking neat." },
  { id: 2, title: "Walk a friendly family dog", category: "pets", pay: "$15", duration: "30 minutes", distance: "Neighborhood example", icon: "🐕", tone: "peach", description: "A short daytime walk with a friendly, familiar family dog." },
  { id: 3, title: "Sweep the patio", category: "clean", pay: "$18", duration: "45 minutes", distance: "Neighborhood example", icon: "🧹", tone: "blue", description: "Sweep leaves and dirt from a small patio and arrange outdoor cushions." },
  { id: 4, title: "Bring bins back after pickup", category: "home", pay: "$10", duration: "15 minutes", distance: "Neighborhood example", icon: "♻️", tone: "lavender", description: "Bring empty bins from the curb back beside the garage." },
  { id: 5, title: "Water garden beds", category: "yard", pay: "$12", duration: "25 minutes", distance: "Neighborhood example", icon: "💧", tone: "yellow", description: "Water outdoor plants using the homeowner's hose and instructions." },
  { id: 6, title: "Help decorate for the season", category: "seasonal", pay: "$30", duration: "About 1 hour", distance: "Neighborhood example", icon: "🎃", tone: "rose", description: "Help arrange simple outdoor decorations at ground level." },
];

function App() {
  const [category, setCategory] = useState("all");
  const [query, setQuery] = useState("");
  const [zip, setZip] = useState("");
  const [modal, setModal] = useState(null);
  const [menuOpen, setMenuOpen] = useState(false);
  const [dark, setDark] = useState(false);
  const [selectedJob, setSelectedJob] = useState(null);

  const visibleJobs = useMemo(() => sampleJobs.filter((job) =>
    (category === "all" || job.category === category) &&
    (job.title + " " + job.description).toLowerCase().includes(query.toLowerCase())
  ), [category, query]);

  function openGate(action, job = null) {
    setSelectedJob(job);
    setModal(action);
  }

  return (
    <div className={dark ? "app dark" : "app"}>
      <header className="header">
        <a className="logo" href="#top" aria-label="Yardly home"><span className="logo-mark">y</span> yardly<span className="dot">.</span></a>
        <button className="mobile-toggle" onClick={() => setMenuOpen(!menuOpen)} aria-label="Toggle menu">☰</button>
        <nav className={menuOpen ? "nav open" : "nav"}>
          <a href="#explore" onClick={() => setMenuOpen(false)}>Explore jobs</a>
          <a href="#categories" onClick={() => setMenuOpen(false)}>Categories</a>
          <a href="#how" onClick={() => setMenuOpen(false)}>How it works</a>
          <a href="#safety" onClick={() => setMenuOpen(false)}>Safety</a>
        </nav>
        <div className="header-actions">
          <button className="icon-button" onClick={() => setDark(!dark)} aria-label="Toggle theme">{dark ? "☀" : "◐"}</button>
          <button className="text-button" onClick={() => openGate("login")}>Log in</button>
          <button className="button button-small" onClick={() => openGate("signup")}>Join Yardly <span>↗</span></button>
        </div>
      </header>

      <main id="top">
        <section className="hero">
          <div className="hero-copy">
            <div className="eyebrow"><span></span> GOOD NEIGHBORS. GREAT LITTLE GIGS.</div>
            <h1>Find a hand.<br/><em>Lend a hand.</em></h1>
            <p className="hero-lede">Yardly brings neighbors together. Find small local tasks, earn money, and make your neighborhood a little better.</p>
            <div className="hero-actions">
              <a className="button" href="#explore">Explore local tasks <span>↓</span></a>
              <button className="button button-outline" onClick={() => openGate("post")}>Post a task <span>＋</span></button>
            </div>
            <div className="hero-proof"><span className="proof-icon">✓</span> Browse freely. Create an account when you're ready to take action.</div>
          </div>
          <div className="hero-art" aria-label="Illustrated neighborhood garden scene">
            <div className="art-sun"></div><div className="art-cloud"></div>
            <div className="art-house"><div className="art-roof"></div><div className="art-window"></div><div className="art-door"></div></div>
            <div className="art-tree tree-a"><i></i></div><div className="art-tree tree-b"><i></i></div>
            <div className="art-hill"></div><div className="art-path"></div>
            <div className="art-person"><i></i><b></b><span></span></div>
            <div className="art-note"><strong>Small jobs.</strong><span>Real neighborhood impact.</span></div>
          </div>
        </section>

        <section className="browse-section" id="explore">
          <div className="section-top">
            <div><div className="eyebrow">THE NEIGHBORHOOD BOARD</div><h2>What's happening <em>nearby?</em></h2><p>Explore example tasks and see how Yardly works before signing up.</p></div>
            <span className="preview-label"><i></i> Preview mode</span>
          </div>
          <div className="search-row">
            <label className="search-box"><span>⌕</span><input value={query} onChange={e => setQuery(e.target.value)} placeholder="Search tasks..." aria-label="Search tasks"/></label>
            <label className="zip-box"><span>⌖</span><input value={zip} onChange={e => setZip(e.target.value.replace(/[^0-9]/g, "").slice(0,5))} placeholder="ZIP code" inputMode="numeric" aria-label="ZIP code"/></label>
          </div>
          <div className="category-row">
            <button className={category === "all" ? "category-chip active" : "category-chip"} onClick={() => setCategory("all")}>All tasks</button>
            {categories.map(item => <button key={item.id} className={category === item.id ? "category-chip active" : "category-chip"} onClick={() => setCategory(item.id)}>{item.icon} {item.name}</button>)}
          </div>
          <div className="job-grid">
            {visibleJobs.map(job => <article className="job-card" key={job.id}>
              <div className={"job-art " + job.tone}><span>{job.icon}</span><small>YARDLY TASK PREVIEW</small></div>
              <div className="job-content"><div className="job-meta"><span>{categories.find(c => c.id === job.category)?.name}</span><span>Example listing</span></div>
                <h3>{job.title}</h3><p>{job.description}</p>
                <div className="job-bottom"><div><strong>{job.pay}</strong><small>{job.duration}</small></div><button onClick={() => openGate("apply", job)}>View & apply <span>↗</span></button></div>
              </div>
            </article>)}
          </div>
          {visibleJobs.length === 0 && <div className="empty-state"><span>🔎</span><h3>No tasks found</h3><p>Try another search or choose a different category.</p><button className="button button-outline" onClick={() => {setQuery("");setCategory("all");}}>Clear filters</button></div>}
          <p className="demo-note">These are sample listings for preview only, not live or available jobs. No one can apply to or contact a homeowner through these examples.</p>
        </section>

        <section className="categories-section" id="categories">
          <div className="section-top"><div><div className="eyebrow">A LITTLE HELP GOES A LONG WAY</div><h2>Find your kind <em>of task.</em></h2><p>Simple, age-appropriate ways to help around the neighborhood.</p></div></div>
          <div className="category-grid">{categories.map(c => <button key={c.id} className={"category-card " + c.tone} onClick={() => {setCategory(c.id);document.getElementById("explore")?.scrollIntoView({behavior:"smooth"});}}><span>{c.icon}</span><strong>{c.name}</strong><small>{c.description}</small><b>Explore tasks ↗</b></button>)}</div>
        </section>

        <section className="how-section" id="how">
          <div className="section-top"><div><div className="eyebrow">EASY AS 1, 2, 3</div><h2>Good things start <em>close to home.</em></h2></div></div>
          <div className="steps">
            <article><span>01</span><div>🔎</div><h3>Explore</h3><p>Browse neighborhood task examples and find the kind of help you need.</p></article>
            <article><span>02</span><div>🙌</div><h3>Join when ready</h3><p>Create an account only when you want to post a task or apply for one.</p></article>
            <article><span>03</span><div>🌱</div><h3>Help your neighbors</h3><p>Connect through Yardly's planned, safety-first task experience.</p></article>
          </div>
        </section>

        <section className="safety-section" id="safety"><div className="safety-icon">🛡️</div><div><div className="eyebrow">SAFETY COMES FIRST</div><h2>Built around trust, <em>not guesswork.</em></h2><p>Yardly is being designed with age-appropriate tasks, identity checks, and guardian involvement as core parts of the experience. These safeguards must be in place before real jobs go live.</p></div><button className="button button-outline" onClick={() => openGate("safety")}>Our safety approach ↗</button></section>
      </main>

      <nav className="mobile-tabs" aria-label="Main navigation">
        <a href="#top" aria-label="Home"><span>⌂</span><small>Home</small></a>
        <a href="#explore" aria-label="Explore tasks"><span>⌕</span><small>Explore</small></a>
        <button onClick={() => openGate("post")} aria-label="Post a task"><span>＋</span><small>Post</small></button>
        <button onClick={() => openGate("signup")} aria-label="Your account"><span>◉</span><small>Account</small></button>
      </nav>
      <footer><a className="logo" href="#top"><span className="logo-mark">y</span> yardly<span className="dot">.</span></a><span>Neighbors helping neighbors.</span><span>© {new Date().getFullYear()} Yardly</span></footer>

      {modal && <div className="modal-backdrop" role="presentation" onMouseDown={e => {if(e.target === e.currentTarget) setModal(null);}}>
        <section className="modal" role="dialog" aria-modal="true" aria-labelledby="modal-title">
          <button className="modal-close" onClick={() => setModal(null)} aria-label="Close">×</button>
          <div className="modal-symbol">{modal === "apply" ? "🌱" : modal === "post" ? "🏡" : modal === "safety" ? "🛡️" : "✨"}</div>
          <div className="eyebrow">{modal === "apply" ? "READY TO GET STARTED?" : modal === "post" ? "HAVE A TASK?" : "WELCOME TO YARDLY"}</div>
          <h2 id="modal-title">{modal === "apply" ? "Join to apply for a task" : modal === "post" ? "Join to post a task" : modal === "login" ? "Welcome back" : modal === "safety" ? "Safety is part of the foundation" : "Your neighborhood starts here"}</h2>
          {selectedJob && <div className="modal-job"><strong>{selectedJob.title}</strong><span>{selectedJob.pay} · {selectedJob.duration}</span></div>}
          <p>{modal === "safety" ? "Before real jobs launch, Yardly needs working identity verification, guardian permissions where required, safe task rules, reporting, and secure communication. We won't present sample listings as real opportunities." : "You can explore Yardly without an account. Account creation and secure applications are not connected in this build yet, so this preview won't collect your personal information or submit a real application."}</p>
          {modal !== "safety" && <div className="modal-status"><span>✓</span><div><strong>You're still in preview mode</strong><small>Signup will open here once the secure account system is connected.</small></div></div>}
          <button className="button modal-primary" onClick={() => setModal(null)}>Back to exploring</button>
        </section>
      </div>}
    </div>
  );
}

export default App;

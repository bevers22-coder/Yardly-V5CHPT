import { useCallback, useEffect, useMemo, useState } from "react";

const categories = [
  { id: "yard", name: "Yard work", icon: "🌿", tone: "sage", description: "Mowing, weeding & yard tidy-ups" },
  { id: "clean", name: "Outdoor cleanup", icon: "🧹", tone: "peach", description: "Leaves, patios & outdoor spaces" },
  { id: "pets", name: "Pet help", icon: "🐾", tone: "lavender", description: "Dog walking & pet check-ins" },
  { id: "home", name: "Around the home", icon: "🏡", tone: "blue", description: "Simple household tasks" },
  { id: "seasonal", name: "Seasonal help", icon: "☀️", tone: "yellow", description: "Seasonal neighborhood jobs" },
  { id: "other", name: "Other tasks", icon: "✨", tone: "rose", description: "Helpful jobs close to home" },
];

const sampleJobs = [
  { id: "sample-1", title: "Help tidy up the backyard", category: "yard", pay_cents: 2500, estimated_minutes: 60, zip_code: "", homeowner_display_name: "Yardly demo", description: "Help rake leaves, gather small branches and leave the yard looking neat.", sample: true },
  { id: "sample-2", title: "Walk a friendly family dog", category: "pets", pay_cents: 1500, estimated_minutes: 30, zip_code: "", homeowner_display_name: "Yardly demo", description: "A short daytime walk with a friendly, familiar family dog.", sample: true },
  { id: "sample-3", title: "Sweep the patio", category: "clean", pay_cents: 1800, estimated_minutes: 45, zip_code: "", homeowner_display_name: "Yardly demo", description: "Sweep leaves and dirt from a small patio and arrange outdoor cushions.", sample: true },
  { id: "sample-4", title: "Bring bins back after pickup", category: "home", pay_cents: 1000, estimated_minutes: 15, zip_code: "", homeowner_display_name: "Yardly demo", description: "Bring empty bins from the curb back beside the garage.", sample: true },
];

async function api(path, options = {}, token = "") {
  const response = await fetch(path, {
    ...options,
    headers: {
      ...(options.body ? { "Content-Type": "application/json" } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...options.headers,
    },
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || data.message || `Request failed (${response.status}).`);
  return data;
}

function money(cents) {
  return new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 }).format((cents || 0) / 100);
}

function App() {
  const [category, setCategory] = useState("all");
  const [query, setQuery] = useState("");
  const [zip, setZip] = useState("");
  const [modal, setModal] = useState(null);
  const [menuOpen, setMenuOpen] = useState(false);
  const [dark, setDark] = useState(false);
  const [selectedJob, setSelectedJob] = useState(null);
  const [jobs, setJobs] = useState([]);
  const [usingSamples, setUsingSamples] = useState(false);
  const [apiReady, setApiReady] = useState(false);
  const [account, setAccount] = useState(null);
  const [signupRole, setSignupRole] = useState("teen");
  const [token, setToken] = useState(() => window.sessionStorage.getItem("yardly_session") || "");
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState("");
  const [formNotice, setFormNotice] = useState("");
  const [myJobs, setMyJobs] = useState([]);
  const [myApplications, setMyApplications] = useState([]);
  const [applicationLists, setApplicationLists] = useState({});
  const [dashboardLoading, setDashboardLoading] = useState(false);

  const loadJobs = useCallback(async () => {
    try {
      const params = new URLSearchParams();
      if (/^\d{5}$/.test(zip)) params.set("zip_code", zip);
      if (category !== "all") params.set("category", category);
      const data = await api(`/api/jobs${params.size ? `?${params}` : ""}`);
      setJobs(data.jobs || []);
      setUsingSamples(false);
      setApiReady(true);
    } catch {
      setJobs(sampleJobs);
      setUsingSamples(true);
      setApiReady(false);
    }
  }, [zip, category]);

  useEffect(() => { loadJobs(); }, [loadJobs]);

  useEffect(() => {
    if (!token) return;
    api("/api/accounts/me", {}, token)
      .then(data => setAccount(data.account))
      .catch(() => {
        window.sessionStorage.removeItem("yardly_session");
        setToken("");
        setAccount(null);
      });
  }, [token]);

  const visibleJobs = useMemo(() => jobs.filter(job =>
    (job.title + " " + job.description).toLowerCase().includes(query.toLowerCase())
  ), [jobs, query]);

  function openGate(action, job = null) {
    setSelectedJob(job);
    setFormError("");
    setFormNotice("");
    setModal(action);
    setMenuOpen(false);
  }

  async function loadDashboard(currentAccount = account) {
    if (!currentAccount || currentAccount.status !== "active") return;
    setDashboardLoading(true);
    try {
      if (currentAccount.role === "household") {
        const data = await api("/api/account/jobs", {}, token);
        setMyJobs(data.jobs || []);
        const entries = await Promise.all((data.jobs || []).map(async job => {
          try {
            const result = await api(`/api/account/jobs/${job.id}/applications`, {}, token);
            return [job.id, result.applications || []];
          } catch { return [job.id, []]; }
        }));
        setApplicationLists(Object.fromEntries(entries));
      } else {
        const data = await api("/api/account/applications", {}, token);
        setMyApplications(data.applications || []);
      }
    } catch (error) {
      setFormError(error.message);
    } finally {
      setDashboardLoading(false);
    }
  }

  useEffect(() => {
    if (modal === "account" && account?.status === "active") loadDashboard(account);
  }, [modal, account?.id, account?.status]);

  async function handleAuth(event, mode) {
    event.preventDefault();
    setBusy(true);
    setFormError("");
    setFormNotice("");
    const values = Object.fromEntries(new FormData(event.currentTarget).entries());
    try {
      if (mode === "signup") {
        await api("/api/accounts", { method: "POST", body: JSON.stringify({
          display_name: values.display_name,
          email: values.email,
          password: values.password,
          role: values.role,
          guardian_email: values.guardian_email || "",
        }) });
      }
      const result = await api("/api/sessions", { method: "POST", body: JSON.stringify({
        email: values.email,
        password: values.password,
      }) });
      window.sessionStorage.setItem("yardly_session", result.access_token);
      setToken(result.access_token);
      setAccount(result.account);
      setFormNotice(mode === "signup" ? "Your account is created. Complete the required verification steps before posting or applying." : "Welcome back.");
      setModal("account");
    } catch (error) {
      setFormError(error.message);
    } finally {
      setBusy(false);
    }
  }

  async function handlePost(event) {
    event.preventDefault();
    setBusy(true);
    setFormError("");
    setFormNotice("");
    const values = Object.fromEntries(new FormData(event.currentTarget).entries());
    try {
      const result = await api("/api/jobs", { method: "POST", body: JSON.stringify({
        title: values.title,
        description: values.description,
        category: values.category,
        pay_cents: Math.round(Number(values.pay) * 100),
        estimated_minutes: Number(values.minutes),
        zip_code: values.zip_code,
      }) }, token);
      setFormNotice(result.message || "Your job was submitted for review.");
      setSelectedJob(null);
      setModal("account");
      await loadDashboard(account);
    } catch (error) {
      setFormError(error.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleApply(event) {
    event.preventDefault();
    if (!selectedJob || selectedJob.sample) return;
    setBusy(true);
    setFormError("");
    setFormNotice("");
    const values = Object.fromEntries(new FormData(event.currentTarget).entries());
    try {
      await api(`/api/jobs/${selectedJob.id}/applications`, {
        method: "POST", body: JSON.stringify({ note: values.note || "" }),
      }, token);
      setFormNotice("Your application was submitted. You can track it from your account.");
      setModal("account");
    } catch (error) {
      setFormError(error.message);
    } finally {
      setBusy(false);
    }
  }

  async function decideApplication(applicationId, decision) {
    setFormError("");
    try {
      await api(`/api/account/applications/${applicationId}`, {
        method: "PATCH", body: JSON.stringify({ decision }),
      }, token);
      await loadDashboard(account);
    } catch (error) {
      setFormError(error.message);
    }
  }

  async function signOut() {
    try { await api("/api/sessions/current", { method: "DELETE" }, token); } catch { /* Clear the local session even if the server session expired. */ }
    window.sessionStorage.removeItem("yardly_session");
    setToken("");
    setAccount(null);
    setMyJobs([]);
    setMyApplications([]);
    setModal(null);
  }

  const authModal = modal === "login" || modal === "signup";
  const title = modal === "apply" ? "Apply for this task" : modal === "post" ? "Post a neighborhood task" : modal === "login" ? "Welcome back" : modal === "signup" ? "Create your Yardly account" : modal === "account" ? "Your Yardly account" : "Safety is part of the foundation";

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
          {account ? <button className="text-button" onClick={() => openGate("account")}>My account</button> : <button className="text-button" onClick={() => openGate("login")}>Log in</button>}
          {!account && <button className="button button-small" onClick={() => openGate("signup")}>Join Yardly <span>↗</span></button>}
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
            <div><div className="eyebrow">THE NEIGHBORHOOD BOARD</div><h2>What's happening <em>nearby?</em></h2><p>Explore approved neighborhood jobs without creating an account.</p></div>
            <span className="preview-label"><i></i> {apiReady ? "Live marketplace" : "Demo preview"}</span>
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
            {visibleJobs.map(job => {
              const cat = categories.find(item => item.id === job.category) || categories[5];
              return <article className="job-card" key={job.id}>
                <div className={"job-art " + cat.tone}><span>{cat.icon}</span><small>{job.sample ? "YARDLY TASK PREVIEW" : "APPROVED NEIGHBORHOOD TASK"}</small></div>
                <div className="job-content"><div className="job-meta"><span>{cat.name}</span><span>{job.sample ? "Example listing" : job.zip_code}</span></div>
                  <h3>{job.title}</h3><p>{job.description}</p>
                  <div className="job-bottom"><div><strong>{money(job.pay_cents)}</strong><small>{job.estimated_minutes} minutes</small></div><button onClick={() => openGate("apply", job)}>View & apply <span>↗</span></button></div>
                </div>
              </article>;
            })}
          </div>
          {visibleJobs.length === 0 && <div className="empty-state"><span>🔎</span><h3>No tasks found</h3><p>Try another search or choose a different category.</p><button className="button button-outline" onClick={() => {setQuery("");setCategory("all");setZip("");}}>Clear filters</button></div>}
          {usingSamples && <p className="demo-note">The API is not reachable right now, so these clearly marked sample tasks are shown for demonstration. They are not live jobs and cannot accept applications.</p>}
          {!usingSamples && apiReady && jobs.length === 0 && <p className="demo-note">There are no approved live jobs matching these filters yet. Sample tasks are intentionally not mixed into live results.</p>}
        </section>

        <section className="categories-section" id="categories">
          <div className="section-top"><div><div className="eyebrow">A LITTLE HELP GOES A LONG WAY</div><h2>Find your kind <em>of task.</em></h2><p>Simple, age-appropriate ways to help around the neighborhood.</p></div></div>
          <div className="category-grid">{categories.map(c => <button key={c.id} className={"category-card " + c.tone} onClick={() => {setCategory(c.id);document.getElementById("explore")?.scrollIntoView({behavior:"smooth"});}}><span>{c.icon}</span><strong>{c.name}</strong><small>{c.description}</small><b>Explore tasks ↗</b></button>)}</div>
        </section>

        <section className="how-section" id="how">
          <div className="section-top"><div><div className="eyebrow">EASY AS 1, 2, 3</div><h2>Good things start <em>close to home.</em></h2></div></div>
          <div className="steps">
            <article><span>01</span><div>🔎</div><h3>Explore</h3><p>Browse approved public tasks before creating an account.</p></article>
            <article><span>02</span><div>🙌</div><h3>Join when ready</h3><p>Create an account when you want to post a task or apply for one.</p></article>
            <article><span>03</span><div>🌱</div><h3>Help your neighbors</h3><p>Applications and new jobs go through the required account and safety checks.</p></article>
          </div>
        </section>

        <section className="safety-section" id="safety"><div className="safety-icon">🛡️</div><div><div className="eyebrow">SAFETY COMES FIRST</div><h2>Built around trust, <em>not guesswork.</em></h2><p>Yardly is being designed with age-appropriate tasks, identity checks, and guardian involvement as core parts of the experience. Manual staff verification is still used in this preview; automated guardian and identity verification are not yet available.</p></div><button className="button button-outline" onClick={() => openGate("safety")}>Our safety approach ↗</button></section>
      </main>

      <nav className="mobile-tabs" aria-label="Main navigation">
        <a href="#top" aria-label="Home"><span>⌂</span><small>Home</small></a>
        <a href="#explore" aria-label="Explore tasks"><span>⌕</span><small>Explore</small></a>
        <button onClick={() => openGate("post")} aria-label="Post a task"><span>＋</span><small>Post</small></button>
        <button onClick={() => openGate("account")} aria-label="Your account"><span>◉</span><small>Account</small></button>
      </nav>
      <footer><a className="logo" href="#top"><span className="logo-mark">y</span> yardly<span className="dot">.</span></a><span>Neighbors helping neighbors.</span><span>© {new Date().getFullYear()} Yardly</span></footer>

      {modal && <div className="modal-backdrop" role="presentation" onMouseDown={e => {if(e.target === e.currentTarget && !busy) setModal(null);}}>
        <section className="modal" role="dialog" aria-modal="true" aria-labelledby="modal-title">
          <button className="modal-close" onClick={() => setModal(null)} aria-label="Close" disabled={busy}>×</button>
          <div className="modal-symbol">{modal === "apply" ? "🌱" : modal === "post" ? "🏡" : modal === "safety" ? "🛡️" : modal === "account" ? "👋" : "✨"}</div>
          <div className="eyebrow">{modal === "apply" ? "READY TO GET STARTED?" : modal === "post" ? "HAVE A TASK?" : "WELCOME TO YARDLY"}</div>
          <h2 id="modal-title">{title}</h2>

          {authModal && <form className="auth-form" onSubmit={event => handleAuth(event, modal)}>
            {modal === "signup" && <>
              <label className="field">Your name<input name="display_name" minLength="2" maxLength="80" autoComplete="name" required placeholder="First and last name"/></label>
              <label className="field">I am joining as<select name="role" required value={signupRole} onChange={event => setSignupRole(event.target.value)}><option value="teen">A teen looking for neighborhood tasks</option><option value="household">A household posting tasks</option></select></label>
              {signupRole === "teen" && <label className="field">Parent or guardian email<input name="guardian_email" type="email" autoComplete="email" required placeholder="guardian@example.com"/></label>}
            </>}
            <label className="field">Email address<input name="email" type="email" autoComplete="email" required placeholder="you@example.com"/></label>
            <label className="field">Password<input name="password" type="password" minLength={modal === "signup" ? 10 : 1} maxLength="128" autoComplete={modal === "signup" ? "new-password" : "current-password"} required placeholder={modal === "signup" ? "At least 10 characters" : "Your password"}/></label>
            <button className="button modal-primary" disabled={busy}>{busy ? "Please wait…" : modal === "signup" ? "Create account" : "Log in"}</button>
            <p className="form-switch">{modal === "signup" ? "Already have an account?" : "New to Yardly?"} <button type="button" onClick={() => openGate(modal === "signup" ? "login" : "signup")}>{modal === "signup" ? "Log in" : "Create an account"}</button></p>
          </form>}

          {modal === "post" && (!account ? <div className="modal-status"><span>✓</span><div><strong>Sign in or create a household account</strong><small>Only verified active household accounts can submit a job.</small></div><button className="button modal-primary" onClick={() => { setSignupRole("household"); openGate("signup"); }}>Create household account</button></div> : account.role !== "household" ? <p>Only household accounts can post neighborhood tasks. Sign in with a household account to continue.</p> : account.status !== "active" ? <p>Your account is currently <strong>{account.status.replaceAll("_", " ")}</strong>. Email verification is required before posting jobs. Staff moderation is currently manual.</p> : <form className="auth-form" onSubmit={handlePost}>
            <label className="field">Task title<input name="title" minLength="5" maxLength="100" required placeholder="e.g. Help rake the front yard"/></label>
            <label className="field">Description<textarea name="description" minLength="20" maxLength="1200" required placeholder="Describe the task, tools provided and any important details."/></label>
            <div className="form-grid">
              <label className="field">Category<select name="category" defaultValue="yard">{categories.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
              <label className="field">ZIP code<input name="zip_code" pattern="[0-9]{5}" inputMode="numeric" minLength="5" maxLength="5" required placeholder="60540"/></label>
              <label className="field">Pay (USD)<input name="pay" type="number" min="5" max="500" step="1" required placeholder="25"/></label>
              <label className="field">Estimated minutes<input name="minutes" type="number" min="15" max="480" step="15" required defaultValue="60"/></label>
            </div>
            <p className="form-help">Jobs are private until staff review and approval. Do not include your home address or private contact details in the public description.</p>
            <button className="button modal-primary" disabled={busy}>{busy ? "Submitting…" : "Submit task for review"}</button>
          </form>)}

          {modal === "apply" && <>{selectedJob && <div className="modal-job"><strong>{selectedJob.title}</strong><span>{money(selectedJob.pay_cents)} · {selectedJob.estimated_minutes} minutes</span></div>}
            {selectedJob?.sample ? <p>This is a demonstration listing, not a real job. It cannot accept applications.</p> : !account ? <div className="modal-status"><span>✓</span><div><strong>Sign in or create a teen account</strong><small>Only active teen accounts with verified email and guardian approval can apply.</small></div><button className="button modal-primary" onClick={() => openGate("signup")}>Create account</button></div> : account.role !== "teen" ? <p>Only teen accounts can apply for neighborhood tasks.</p> : account.status !== "active" ? <p>Your account is currently <strong>{account.status.replaceAll("_", " ")}</strong>. Email verification and guardian approval are required before applying. Staff moderation is currently manual.</p> : <form className="auth-form" onSubmit={handleApply}>
              <label className="field">Message to the household (optional)<textarea name="note" maxLength="500" placeholder="Tell them briefly why you're a good fit."/></label>
              <p className="form-help">Only apply if the task is age-appropriate and you have guardian permission. Do not share your personal contact information here.</p>
              <button className="button modal-primary" disabled={busy}>{busy ? "Submitting…" : "Send application"}</button>
            </form>}
          </>}

          {modal === "account" && <div className="account-panel">
            {!account ? <><p>Sign in or create an account to see your jobs, applications and account status.</p><button className="button modal-primary" onClick={() => openGate("login")}>Log in</button><button className="button button-outline modal-primary" onClick={() => openGate("signup")}>Create account</button></> : <>
              <div className="account-summary"><strong>{account.display_name}</strong><span>{account.email}</span><small>{account.role === "teen" ? "Teen account" : "Household account"} · {account.status.replaceAll("_", " ")}</small></div>
              {account.status !== "active" && <p className="form-help">Some actions remain locked until required email verification and, for teen accounts, guardian approval are completed by the current manual staff process.</p>}
              {dashboardLoading ? <p>Loading your activity…</p> : account.status === "active" && account.role === "household" ? <div className="dashboard-list"><h3>Your posted tasks</h3>{myJobs.length === 0 ? <p>You haven't posted any tasks yet.</p> : myJobs.map(job => <article key={job.id}><strong>{job.title}</strong><small>{money(job.pay_cents)} · {job.status.replaceAll("_", " ")}</small>{(applicationLists[job.id] || []).map(applicant => <div className="applicant-row" key={applicant.id}><span><b>{applicant.teen_display_name}</b><small>{applicant.note || "No message"} · {applicant.status}</small></span>{applicant.status === "pending" && job.status === "open" && <span className="decision-actions"><button onClick={() => decideApplication(applicant.id, "accepted")}>Accept</button><button onClick={() => decideApplication(applicant.id, "declined")}>Decline</button></span>}</div>)}</article>)}</div> : account.status === "active" && account.role === "teen" ? <div className="dashboard-list"><h3>Your applications</h3>{myApplications.length === 0 ? <p>You haven't applied to any tasks yet.</p> : myApplications.map(item => <article key={item.id}><strong>{item.job_title}</strong><small>{money(item.pay_cents)} · Application: {item.status} · Job: {item.job_status}</small></article>)}</div> : null}
              <button className="button button-outline modal-primary" onClick={signOut}>Sign out</button>
            </>}
          </div>}

          {modal === "safety" && <p>Before real jobs launch, Yardly needs verified identity, genuine guardian consent, age-appropriate task rules, reporting, and secure communication. The current account approval flow is manually controlled by staff and is not a substitute for a verified guardian portal or identity checks.</p>}

          {formError && <p className="form-error" role="alert">{formError}</p>}
          {formNotice && <p className="form-notice" role="status">{formNotice}</p>}
          {modal !== "login" && modal !== "signup" && modal !== "post" && modal !== "apply" && modal !== "account" && <button className="button modal-primary" onClick={() => setModal(null)}>Back to exploring</button>}
        </section>
      </div>}
    </div>
  );
}

export default App;

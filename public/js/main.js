const CASE_STUDIES = {
  recon: "recon",
  devsecops: "devsecops",
  cloudnative: "cloudnative",
  felchat: "felchat",
  felpesa: "felpesa",
  zerotrust: "zero-trust",
};


const menuToggle = document.getElementById("menuToggle");
const navLinks = document.getElementById("navLinks");

// Mobile navigation
menuToggle.addEventListener("click", () => {
  const isOpen = navLinks.classList.toggle("active");

  menuToggle.setAttribute("aria-expanded", isOpen);
  menuToggle.textContent = isOpen ? "✕" : "☰";
});

// Close menu after selecting a navigation link
document.querySelectorAll(".nav-links a").forEach(link => {
  link.addEventListener("click", () => {
    navLinks.classList.remove("active");
    menuToggle.setAttribute("aria-expanded", "false");
    menuToggle.textContent = "☰";
  });
});

function safeUrl(value) {
  return /^https?:\/\//i.test(value || "") ? value : "";
}

const DIAGRAMS = {
  felpesadigitalwallet: "felpesa",
  zerotrustapigateway: "zero-trust",
  felchataisecurityassistant: "felchat",
  cloudnativesiem: "siem",
  devsecopshoneypotfactory: "honeypot",
  reconplatform: "recon"
};

// ---------- Projects (from the database; static HTML stays as fallback) ----------
async function loadProjects() {
  const grid = document.getElementById("projectsGrid");
  if (!grid) return;

  try {
    const response = await fetch("/api/projects");
    if (!response.ok) return;

    const projects = await response.json();
    if (!Array.isArray(projects) || !projects.length) return;

    grid.replaceChildren();

    const anyFeatured = projects.some(p => Number(p.featured));

    projects.forEach((project, index) => {
      const card = document.createElement("article");
      const featured = anyFeatured ? Boolean(Number(project.featured)) : index < 3;
      card.className = featured ? "project-card is-featured" : "project-card";

      const body = document.createElement("div");
      body.className = "project-body";

      const number = document.createElement("span");
      number.className = "project-number";
      number.textContent = String(index + 1).padStart(2, "0");
      body.appendChild(number);

      const title = document.createElement("h3");
      title.textContent = project.title;
      const description = document.createElement("p");
      description.textContent = project.description;
      body.append(title, description);

      const techs = (project.technologies || "").split(",")
        .map(t => t.trim()).filter(Boolean);
      if (techs.length) {
        const tags = document.createElement("div");
        tags.className = "tags";
        techs.forEach(t => {
          const tag = document.createElement("span");
          tag.textContent = t;
          tags.appendChild(tag);
        });
        body.appendChild(tags);
      }

      const url = safeUrl(project.github_url);
      const demo = safeUrl(project.demo_url);
      if (url || demo) {
        const links = document.createElement("div");
        links.className = "project-links";
        const addLink = (href, label, style) => {
          const link = document.createElement("a");
          link.className = "btn btn-small " + style;
          link.href = href;
          link.target = "_blank";
          link.rel = "noopener noreferrer";
          link.textContent = label;
          links.appendChild(link);
        };
        if (url) addLink(url, "GitHub Repo ↗", "btn-primary");
        if (demo) {
          const isVideo = /youtube\.com|youtu\.be|loom\.com|\.(mp4|webm)($|\?)/i.test(demo);
          addLink(demo, isVideo ? "Watch demo ↗" : "Live Demo ↗", "btn-outline");
        }
        body.appendChild(links);
      }
      const key = project.title.toLowerCase().replace(/[^a-z0-9]/g, "");
      const slug = Object.keys(CASE_STUDIES).find(k => key.startsWith(k));
      if (slug) {
        const study = document.createElement("a");
        study.className = "btn btn-outline btn-small";
        study.href = "/case-studies/" + CASE_STUDIES[slug] + ".html";
        study.textContent = "Case study →";
        const row = body.querySelector(".project-links") || body.appendChild(
          Object.assign(document.createElement("div"), {className: "project-links"}));
        row.appendChild(study);
      }
      if (project.details) {
        const more = document.createElement("details");
        more.className = "project-more";
        const summary = document.createElement("summary");
        summary.textContent = "More details";
        const text = document.createElement("p");
        text.textContent = project.details;
        more.append(summary, text);
        body.insertBefore(more, body.querySelector(".project-links"));
        card.classList.add("can-open");
        card.addEventListener("click", event => {
          if (event.target.closest("a, summary") || String(window.getSelection())) return;
          more.open = !more.open;
        });
      }
      card.appendChild(body);

      // Diagram first, then the photo set in the admin page (if any)
      const diagram = DIAGRAMS[project.title.toLowerCase().replace(/[^a-z0-9]/g, "")];
      const media = document.createElement("div");
      media.className = "project-media";
      const addImage = (src, alt) => {
        const img = document.createElement("img");
        img.src = src;
        img.alt = project.title + " " + alt;
        img.loading = "lazy";
        img.className = "project-image";
        media.appendChild(img);
      };
      if (diagram) addImage("img/" + diagram + ".svg", "architecture diagram");
      const photo = safeUrl(project.image_url);
      if (photo) addImage(photo, "screenshot");
      if (media.children.length) card.appendChild(media);

      if (!featured && !grid.querySelector(".more-heading")) {
        const heading = document.createElement("h3");
        heading.className = "more-heading";
        heading.textContent = "More projects";
        grid.appendChild(heading);
      }
      grid.appendChild(card);
    });
  } catch (error) {
    console.error(error);
  }
}

// ---------- Skills and experience (editable from admin) ----------
async function loadProfile() {
  try {
    const response = await fetch("/api/profile");
    if (!response.ok) return;
    const profile = await response.json();

    const skillsGrid = document.getElementById("skillsGrid");
    if (skillsGrid && profile.skills && profile.skills.length) {
      skillsGrid.replaceChildren();
      profile.skills.forEach(item => {
        const card = document.createElement("article");
        card.className = "skill-card";
        const title = document.createElement("h3");
        title.textContent = item.title;
        const details = document.createElement("p");
        details.textContent = item.details || "";
        card.append(title, details);
        skillsGrid.appendChild(card);
      });
    }

    const section = document.getElementById("experience");
    const list = document.getElementById("experienceList");
    if (section && list && profile.experience && profile.experience.length) {
      list.replaceChildren();
      profile.experience.forEach(item => {
        const entry = document.createElement("article");
        entry.className = "experience-item";
        const title = document.createElement("h3");
        title.textContent = item.title;
        entry.appendChild(title);
        if (item.subtitle) {
          const sub = document.createElement("p");
          sub.className = "experience-sub";
          sub.textContent = item.subtitle;
          entry.appendChild(sub);
        }
        if (item.details) {
          const text = document.createElement("p");
          text.textContent = item.details;
          entry.appendChild(text);
        }
        list.appendChild(entry);
      });
      section.hidden = false;
    }
  } catch (error) {
    console.error(error);
  }
}

// ---------- Public blog with search ----------
function formatDate(value) {
  const date = new Date(value.replace(" ", "T").slice(0, 19) + "Z");
  return date.toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });
}

let allPosts = [];

function renderPosts(posts) {
  const container = document.getElementById("blogPosts");
  container.replaceChildren();

  if (!posts.length) {
    container.textContent = allPosts.length
      ? "No articles match your search."
      : "New articles coming soon.";
    return;
  }

  posts.forEach(post => {
    const article = document.createElement("article");
    article.className = "project-card";

    const number = document.createElement("span");
    number.className = "project-number";
    number.textContent = "INSIGHT";

    const title = document.createElement("h3");
    const titleLink = document.createElement("a");
    titleLink.className = "blog-link";
    titleLink.href = "/blog/" + encodeURIComponent(post.id);
    titleLink.textContent = post.title;
    title.appendChild(titleLink);

    const excerpt = document.createElement("p");
    const text = post.content
      .replace(/^[ \t]*https:\/\/\S+\.(png|jpe?g|webp|gif|svg)[ \t]*(\|.*)?$/gim, "").trim();
    excerpt.textContent = text.slice(0, 220) + (text.length > 220 ? "..." : "");

    const dates = document.createElement("p");
    dates.className = "project-note";
    const published = post.published_at || post.created_at;
    dates.textContent = [
      published ? "Published " + formatDate(published) : "",
      post.updated_at ? "Edited " + formatDate(post.updated_at) : ""
    ].filter(Boolean).join(" · ");

    article.append(number, title, dates, excerpt);

    container.appendChild(article);
  });
}

async function loadBlogPosts() {
  const container = document.getElementById("blogPosts");

  try {
    const response = await fetch("/api/posts");

    if (!response.ok) {
      throw new Error("Unable to load articles.");
    }

    allPosts = await response.json();
    allPosts.sort((a, b) => b.id - a.id);
    if (!allPosts.length) return;   // section stays hidden until there is an article
    document.getElementById("blog").hidden = false;
    document.getElementById("blogNav").hidden = false;
    renderPosts(allPosts);

  } catch (error) {
    console.error(error);
  }
}

const searchBox = document.getElementById("blogSearch");
if (searchBox) {
  searchBox.addEventListener("input", () => {
    const query = searchBox.value.trim().toLowerCase();
    renderPosts(!query ? allPosts : allPosts.filter(post =>
      (post.title + " " + post.content).toLowerCase().includes(query)));
  });
}

// ---------- Contact form ----------
const contactForm = document.getElementById("contactForm");
if (contactForm) {
  contactForm.addEventListener("submit", async event => {
    event.preventDefault();
    const note = document.getElementById("contactStatus");
    const button = contactForm.querySelector("button");
    note.textContent = "Sending...";
    button.disabled = true;

    try {
      const response = await fetch("/api/contact", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({
          name: document.getElementById("contactName").value,
          email: document.getElementById("contactEmail").value,
          message: document.getElementById("contactMessage").value,
          website: document.getElementById("contactWebsite").value
        })
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || "Could not send.");
      contactForm.reset();
      note.textContent = "Thanks! Your message was sent.";
    } catch (error) {
      note.textContent = error.message;
    } finally {
      button.disabled = false;
    }
  });
}

async function showNowLink() {
  try {
    const response = await fetch("/api/now");
    if (response.ok && (await response.json()).content) {
      document.getElementById("nowNav").hidden = false;
    }
  } catch (error) {
    console.error(error);
  }
}

loadProjects();
showNowLink();
loadProfile();
loadBlogPosts();

document.getElementById("year").textContent = new Date().getFullYear();

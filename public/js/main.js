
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


// Public blog: display published articles only
async function loadBlogPosts() {
  const container = document.getElementById("blogPosts");

  try {
    const response = await fetch("/api/posts");

    if (!response.ok) {
      throw new Error("Unable to load articles.");
    }

    const posts = await response.json();
    container.replaceChildren();

    if (!posts.length) {
      container.textContent = "New articles coming soon.";
      return;
    }

    posts.forEach(post => {
      const article = document.createElement("article");
      article.className = "project-card";

      const number = document.createElement("span");
      number.className = "project-number";
      number.textContent = "INSIGHT";

      const title = document.createElement("h3");
      title.textContent = post.title;

      const excerpt = document.createElement("p");
      excerpt.textContent = post.content.slice(0, 220) +
        (post.content.length > 220 ? "..." : "");

      article.append(number, title, excerpt);

      article.style.cursor = "pointer";
      article.addEventListener("click", () => {
        window.location.href = "post.html?id=" + encodeURIComponent(post.id);
      });

      container.appendChild(article);
    });

  } catch (error) {
    container.textContent = "Articles are temporarily unavailable.";
    console.error(error);
  }
}

loadBlogPosts();

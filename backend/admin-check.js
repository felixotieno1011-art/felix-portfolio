
let token = sessionStorage.getItem("adminToken");

function status(message) {
  document.getElementById("status").textContent = message;
}

async function request(path, options={}) {
  const headers = {
    "Content-Type":"application/json",
    ...(options.headers || {})
  };
  if (token) headers.Authorization = "Bearer " + token;

  const response = await fetch(path,{...options,headers});
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Request failed");
  return data;
}

function showDashboard() {
  document.getElementById("loginPanel").classList.add("hidden");
  document.getElementById("dashboard").classList.remove("hidden");
  loadProjects();
  loadPosts();
}

document.getElementById("loginForm").addEventListener("submit",async event=>{
  event.preventDefault();
  try {
    const result = await request("/api/admin/login",{
      method:"POST",
      body:JSON.stringify({
        username:document.getElementById("username").value,
        password:document.getElementById("password").value
      })
    });
    token=result.token;
    sessionStorage.setItem("adminToken",token);
    document.getElementById("password").value="";
    showDashboard();
    status("Successfully signed in.");
  } catch(error) {status(error.message);}
});

async function loadProjects() {
  try {
    const projects=await request("/api/admin/projects");
    document.getElementById("totalProjects").textContent=projects.length;
    document.getElementById("publishedProjects").textContent=projects.filter(p=>p.published).length;
    document.getElementById("draftProjects").textContent=projects.filter(p=>!p.published).length;

    const container=document.getElementById("projects");
    container.replaceChildren();

    if (!projects.length) {
      container.textContent="No projects added yet.";
      return;
    }

    projects.forEach(project=>{
      const item=document.createElement("article");
      item.className="project";

      const number=document.createElement("span");
      number.className="project-number";
      number.textContent="PROJECT / "+String(project.id).padStart(2,"0");

      const heading=document.createElement("h3");
      heading.textContent=project.title;

      const description=document.createElement("p");
      description.textContent=project.description;

      const badge=document.createElement("span");
      badge.className="status"+(project.published?"":" draft");
      badge.textContent=project.published?"Published":"Draft";

      const tags=document.createElement("div");
      tags.className="tags";
      (project.technologies||"").split(",").filter(Boolean).forEach(value=>{
        const tag=document.createElement("span");
        tag.textContent=value.trim();
        tags.appendChild(tag);
      });

      const edit=document.createElement("button");
      edit.className="btn btn-outline";
      edit.textContent="Edit";
      edit.onclick=()=>editProject(project);

      const remove=document.createElement("button");
      remove.className="btn btn-danger";
      remove.textContent="Delete";
      remove.onclick=()=>deleteProject(project.id);

      item.append(number,heading,description,badge,tags,edit,remove);
      container.appendChild(item);
    });
  } catch(error) {status(error.message);}
}

document.getElementById("projectForm").addEventListener("submit",async event=>{
  event.preventDefault();
  const id=document.getElementById("projectId").value;
  const project={
    title:document.getElementById("title").value,
    description:document.getElementById("description").value,
    technologies:document.getElementById("technologies").value,
    github_url:document.getElementById("github").value,
    image_url:document.getElementById("image").value,
    published:document.getElementById("published").checked
  };

  try {
    await request(id?"/api/admin/projects/"+id:"/api/admin/projects",{
      method:id?"PUT":"POST",
      body:JSON.stringify(project)
    });
    status(id?"Project updated.":"Project created.");
    resetForm();
    loadProjects();
  } catch(error) {status(error.message);}
});

function editProject(project) {
  document.getElementById("projectId").value=project.id;
  document.getElementById("title").value=project.title;
  document.getElementById("description").value=project.description;
  document.getElementById("technologies").value=project.technologies||"";
  document.getElementById("github").value=project.github_url||"";
  document.getElementById("image").value=project.image_url||"";
  document.getElementById("published").checked=Boolean(project.published);
  window.scrollTo({top:0,behavior:"smooth"});
}

function resetForm() {
  document.getElementById("projectForm").reset();
  document.getElementById("projectId").value="";
}

async function deleteProject(id) {
  if (!confirm("Permanently delete this project?")) return;
  try {
    await request("/api/admin/projects/"+id,{method:"DELETE"});
    status("Project deleted.");
    loadProjects();
  } catch(error) {status(error.message);}
}


async function loadPosts() {
  const container = document.getElementById("posts");

  try {
    const posts = await request("/api/admin/posts");
    container.replaceChildren();

    if (!posts.length) {
      container.textContent = "No articles yet. Create your first article above.";
      return;
    }

    posts.forEach(post => {
      const article = document.createElement("div");
      article.className = "project-card";

      const heading = document.createElement("h3");
      heading.textContent = post.title;

      const preview = document.createElement("p");
      preview.textContent = (post.content || "").slice(0, 180) +
        (post.content.length > 180 ? "..." : "");

      const statusLabel = document.createElement("p");
      statusLabel.textContent = post.published ? "Published" : "Draft";

      const editButton = document.createElement("button");
      editButton.className = "btn btn-outline";
      editButton.textContent = "Edit";
      editButton.addEventListener("click", () => editPost(post));

      const deleteButton = document.createElement("button");
      deleteButton.className = "btn btn-outline";
      deleteButton.textContent = "Delete";
      deleteButton.addEventListener("click", () => deletePost(post.id));

      article.append(heading, preview, statusLabel, editButton, deleteButton);
      container.appendChild(article);
    });
  } catch (error) {
    container.textContent = error.message;
  }
}

document.getElementById("postForm").addEventListener("submit", async event => {
  event.preventDefault();

  const id = document.getElementById("postId").value;
  const post = {
    title: document.getElementById("postTitle").value,
    content: document.getElementById("postContent").value,
    published: document.getElementById("postPublished").checked
  };

  try {
    await request(id ? "/api/admin/posts/" + id : "/api/admin/posts", {
      method: id ? "PUT" : "POST",
      body: JSON.stringify(post)
    });

    status(id ? "Article updated." : "Article created.");
    resetPostForm();
    loadPosts();
  } catch (error) {
    status(error.message);
  }
});

function editPost(post) {
  document.getElementById("postId").value = post.id;
  document.getElementById("postTitle").value = post.title;
  document.getElementById("postContent").value = post.content;
  document.getElementById("postPublished").checked = Boolean(post.published);
  document.getElementById("postForm").scrollIntoView({behavior:"smooth"});
}

function resetPostForm() {
  document.getElementById("postForm").reset();
  document.getElementById("postId").value = "";
}

async function deletePost(id) {
  if (!confirm("Permanently delete this article?")) return;

  try {
    await request("/api/admin/posts/" + id, {method:"DELETE"});
    status("Article deleted.");
    loadPosts();
  } catch (error) {
    status(error.message);
  }
}

async function logout() {
  try {
    await request("/api/admin/logout",{
      method:"POST",body:JSON.stringify({})
    });
  } catch(error) {}
  sessionStorage.removeItem("adminToken");
  token=null;
  location.reload();
}

if(token) {
  request("/api/admin/me")
    .then(showDashboard)
    .catch(()=>{
      sessionStorage.removeItem("adminToken");
      token=null;
    });
}

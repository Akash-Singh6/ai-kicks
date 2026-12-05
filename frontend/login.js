const form = document.querySelector("#login-form");
const status = document.querySelector("#login-status");
const button = document.querySelector("#login-button");

let client = null;

function setStatus(message, isError = false) {
  status.textContent = message;
  status.classList.toggle("error", isError);
}

async function boot() {
  try {
    const config = await loadKickzConfig();
    client = createKickzClient(config);
    const { data, error } = await client.auth.getUser();
    if (!error && data.user) {
      window.location.replace("/admin");
      return;
    }
    button.disabled = false;
    setStatus("");
  } catch (error) {
    button.disabled = true;
    setStatus(error.message || "Sign-in is unavailable.", true);
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!client) return;
  button.disabled = true;
  setStatus("Signing in…");
  try {
    const { error } = await client.auth.signInWithPassword({
      email: form.email.value.trim(),
      password: form.password.value,
    });
    if (error) throw error;
    window.location.replace("/admin");
  } catch (error) {
    button.disabled = false;
    setStatus(error.message || "Sign-in failed.", true);
  }
});

boot();

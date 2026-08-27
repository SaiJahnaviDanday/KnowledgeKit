const messages = document.getElementById("messages");
const form = document.getElementById("chat-form");
const input = document.getElementById("message-input");
const button = form.querySelector("button");

function addMessage(text, kind) {
  const div = document.createElement("div");
  div.className = `bubble ${kind}`;
  div.textContent = text;
  messages.appendChild(div);
  messages.scrollTop = messages.scrollHeight;
  return div;
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const text = input.value.trim();
  if (!text) return;

  addMessage(text, "user");
  input.value = "";
  input.focus();

  button.disabled = true;
  const typing = addMessage("Thinking...", "bot");

  try {
    const response = await fetch("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: text })
    });

    const data = await response.json();
    if (data.error) {
      typing.textContent = data.error;
    } else {
      const reply = data.reply || "No response.";
      const ttft = typeof data.ttft_ms === "number" ? `TTFT: ${data.ttft_ms.toFixed(2)} ms` : "TTFT: n/a";
      const total = typeof data.total_ms === "number" ? `Full response: ${data.total_ms.toFixed(2)} ms` : "Full response: n/a";
      typing.textContent = `${reply}\n\n${ttft}\n${total}`;
    }
  } catch (error) {
    typing.textContent = "Failed to reach the server.";
  } finally {
    button.disabled = false;
    messages.scrollTop = messages.scrollHeight;
  }
});

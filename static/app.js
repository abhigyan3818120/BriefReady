// All user text is rendered with textContent / value, never innerHTML.
const $ = (id) => document.getElementById(id);
const GROUPS = [["Confirmed", ["supported", "excluded"]], ["Unclear", ["needs_review"]],
  ["Missing", []], ["Other wording, check by hand", ["context_only", "not_recognised"]]];
let questions = [];

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}
function button(text, onClick) {
  const b = el("button", text, "quiet");
  b.onclick = onClick;
  return b;
}
function reset() { $("results").hidden = true; $("message").textContent = ""; }

function renderQuestions() {
  $("questions").replaceChildren(...questions.map((q, i) => {
    const li = el("li");
    const input = el("input");
    input.type = "text"; input.value = q.text; input.setAttribute("aria-label", "Question");
    input.oninput = () => (q.text = input.value);
    li.append(input, el("small", `${q.priority}: ${q.reason}${q.waiting ? " Awaiting confirmation." : ""}`));
    li.append(
      button("Move up", () => { if (i) [questions[i - 1], questions[i]] = [q, questions[i - 1]]; renderQuestions(); }),
      button("Mark handled", () => { q.waiting = true; renderQuestions(); }),
      button("Record client answer", () => {
        if (li.querySelector(".answer")) return;
        const box = el("div", "", "answer"), ans = el("input");
        ans.type = "text"; ans.setAttribute("aria-label", "Client’s answer"); ans.placeholder = "Client’s answer, as they said it";
        box.append(ans, button("Confirm I reviewed this answer", () => {
          if (!ans.value.trim()) return;
          $("deliverables").value += `\n${q.text} Client answered: “${ans.value.trim()}”`;
          questions.splice(questions.indexOf(q), 1);
          renderQuestions();
        }));
        li.append(box); ans.focus();
      }),
      button("Remove", () => { questions.splice(i, 1); renderQuestions(); })
    );
    return li;
  }));
}

function render(data) {
  $("notice").textContent = data.review_notice;
  $("original").textContent = $("request").value;
  $("findings").replaceChildren(...GROUPS.flatMap(([title, statuses]) => {
    const items = title === "Missing"
      ? data.gaps.map((g) => el("li", `${g.label}: ${g.note}`))
      : data.findings.filter((f) => statuses.includes(f.status)).map((f) => {
          const li = el("li");
          li.append(el("mark", f.evidence, f.status),
            el("small", f.status === "excluded" ? `${f.label}: not wanted` : f.label));
          return li;
        });
    const ul = el("ul");
    ul.append(...(items.length ? items : [el("li", "Nothing here.")]));
    return [el("h3", title), ul];
  }));
  const lines = (status) => data.findings.filter((f) => f.status === status)
    .map((f) => `${f.label}: “${f.evidence}”`);
  const site = data.findings.find((f) => f.field === "website" && f.status === "supported");
  $("goal").value = site ? site.evidence : "To be confirmed";
  $("deliverables").value = lines("supported").join("\n") || "To be confirmed";
  $("constraints").value = lines("excluded").join("\n");
  $("unresolved").value = [...lines("needs_review"), ...data.gaps.map((g) => `${g.label}: To be confirmed`)].join("\n");
  const items = data.findings.filter((f) => f.status === "supported" &&
    !["deadline", "budget", "content_owner", "acceptance"].includes(f.field));
  $("checklist").value = [...items.map((f) => `[ ] ${f.label}: “${f.evidence}”`),
    ...data.gaps.map((g) => `[ ] ${g.label}: To be confirmed`),
    ...data.findings.filter((f) => f.status === "needs_review").map((f) => `[ ] ${f.label}: To be confirmed`)].join("\n");
  questions = data.questions.map((q) => ({ ...q }));
  renderQuestions();
  $("results").hidden = false;
}

$("analyse").onclick = async () => {
  reset();
  $("analyse").disabled = true;
  $("message").textContent = "Analysing…";
  try {
    const res = await fetch("/api/analyse", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ request_text: $("request").value }),
    });
    const data = await res.json();
    if (!data.ok) throw new Error(data.message);
    render(data);
    $("message").textContent = "Done. Check every item before you share it.";
  } catch (e) {
    $("message").textContent = e instanceof TypeError || e instanceof SyntaxError
      ? "Couldn’t reach the server. Try again." : e.message;
  } finally { $("analyse").disabled = false; }
};

async function copy(text) {
  try { await navigator.clipboard.writeText(text); $("message").textContent = "Copied."; }
  catch { alert("Copy failed. Select the text and copy it by hand."); }
}
$("copyBrief").onclick = () => copy(["goal", "deliverables", "constraints", "unresolved", "checklist"]
  .map((id) => `${$(id).parentElement.firstChild.textContent.trim()}\n${$(id).value}`).join("\n\n"));
$("copyQuestions").onclick = () => copy(questions.filter((q) => !q.waiting).map((q) => `- ${q.text}`).join("\n"));
$("example").onclick = () => {
  $("request").value = "The café has been operating for five years. Build a modern website for my café quickly. It should show our menu and let customers contact us. Do not include online ordering.";
  reset();
};
$("request").oninput = () => { reset(); $("count").textContent = `${$("request").value.length} characters.`; };

(() => {
  const form = document.querySelector('#analyse-form');
  if (!form) return;

  const input = document.querySelector('#request-text');
  const count = document.querySelector('#char-count');
  const button = document.querySelector('#analyse-button');
  const error = document.querySelector('#analysis-error');
  const results = document.querySelector('#results');
  const sample = document.querySelector('#use-sample');
  const llmToggle = document.querySelector('#use-llm');
  const csrf = document.querySelector('meta[name="csrf-token"]')?.content || '';
  const isAuthenticated = document.querySelector('meta[name="briefready-authenticated"]')?.content === 'true';
  let latest = null;
  const sampleText = 'The café has been operating for five years. Build a modern website for my café quickly. It should show our menu and let customers contact us. Do not include online ordering.';

  const safeText = (value) => String(value ?? '');
  const make = (tag, className = '', value) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (value !== undefined) node.textContent = safeText(value);
    return node;
  };
  const normalise = (value) => safeText(value).replaceAll('_', ' ').trim();

  function updateCount() {
    if (!count || !input) return;
    const length = input.value.length;
    count.textContent = `${length.toLocaleString()} / 5,000 characters.`;
    count.classList.toggle('over-limit', length > 5000);
  }

  input?.addEventListener('input', updateCount);
  updateCount();

  sample?.addEventListener('click', () => {
    input.value = sampleText;
    input.dispatchEvent(new Event('input', { bubbles: true }));
    input.focus();
  });

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    if (!input || !button || !results) return;
    if (error) error.textContent = '';
    if (!input.value.trim()) {
      if (error) error.textContent = 'Paste the client’s original request to begin.';
      input.focus();
      return;
    }
    if (input.value.length > 5000) {
      if (error) error.textContent = 'This request is over the 5,000 character limit.';
      return;
    }

    const originalLabel = button.innerHTML;
    button.disabled = true;
    button.setAttribute('aria-busy', 'true');
    button.textContent = 'Finding the signal…';
    form.classList.add('is-analysing');
    results.hidden = true;
    try {
      const endpoint = isAuthenticated ? '/api/workspace/analyse' : '/api/analyse';
      const headers = { 'Content-Type': 'application/json' };
      if (isAuthenticated) headers['X-CSRF-Token'] = csrf;
      const response = await fetch(endpoint, {
        method: 'POST',
        headers,
        body: JSON.stringify({ request_text: input.value, use_llm: Boolean(llmToggle?.checked) })
      });
      const contentType = response.headers.get('content-type') || '';
      if (!contentType.includes('application/json')) {
        throw new Error('The server returned a page instead of analysis data. Refresh the page and try again.');
      }
      const payload = await response.json();
      if (!response.ok || payload.ok === false) throw new Error(payload.message || 'Analysis failed. Please try again.');
      if (!Array.isArray(payload.findings) || !payload.readiness || !Array.isArray(payload.questions)) {
        throw new Error('The analysis response was incomplete. Please refresh and try again.');
      }
      latest = payload;
      render(payload);
    } catch (err) {
      if (error) error.textContent = err.message || 'Something went wrong. Please try again.';
    } finally {
      button.disabled = false;
      button.removeAttribute('aria-busy');
      form.classList.remove('is-analysing');
      button.innerHTML = originalLabel || 'Make sense of it <span>↗</span>';
    }
  });

  function render(data) {
    results.replaceChildren();
    const summary = data.summary || {};
    const questionsList = Array.isArray(data.questions) ? data.questions : [];
    const findingsList = Array.isArray(data.findings) ? data.findings : [];

    const top = make('div', 'result-top');
    top.append(make('div', 'step', 'ANALYSIS COMPLETE'));
    top.append(make('span', 'status-pill', normalise(data.brief_status || 'draft for review')));
    results.append(top, make('h2', '', 'Here’s what the request is telling us.'));

    const readiness = data.readiness || {};
    const readinessScore = Math.max(0, Math.min(100, Number(readiness.score) || 0));
    const readinessPanel = make('section', 'readiness-panel');
    const ring = make('div', 'readiness-ring');
    ring.style.setProperty('--readiness', `${readinessScore}%`);
    ring.setAttribute('role', 'img');
    ring.setAttribute('aria-label', `Brief coverage ${readinessScore} percent`);
    const ringValue = make('span', 'readiness-value', `${readinessScore}%`);
    ring.append(ringValue);
    const readinessCopy = make('div', 'readiness-copy');
    readinessCopy.append(make('div', 'step', 'A QUICK READ ON COMPLETENESS'));
    readinessCopy.append(make('h3', '', readiness.label || 'Brief coverage'));
    readinessCopy.append(make('p', '', `${Number(readiness.covered) || 0} of ${Number(readiness.total) || 0} tracked brief areas have recognised evidence.`));
    readinessCopy.append(make('small', '', 'Coverage is not correctness, AI confidence, or client approval. Review every finding and close every open question.'));
    readinessPanel.append(ring, readinessCopy);
    results.append(readinessPanel);

    const overviewData = data.project_overview || {};
    const overview = make('section', 'project-overview');
    overview.append(make('div', 'step', 'PROJECT SNAPSHOT'));
    overview.append(make('h3', '', overviewData.title || 'Project overview'));
    if (overviewData.description) overview.append(make('p', 'overview-description', overviewData.description));
    [
      ['Objectives and scope signals', overviewData.objectives],
      ['Confirmed in-scope capabilities', overviewData.in_scope],
      ['Explicitly excluded', overviewData.out_of_scope],
      ['Items requiring a decision', overviewData.to_confirm],
      ['Context from the request', overviewData.context_notes],
      ['Assumptions to confirm', overviewData.assumptions],
      ['Potential delivery risks', overviewData.risks],
      ['Checks worth discussing · not agreed scope', overviewData.suggested_checks]
    ].forEach(([heading, values]) => {
      if (!Array.isArray(values) || !values.length) return;
      overview.append(make('h4', '', heading));
      const list = make('ul', 'overview-list');
      values.forEach((value) => list.append(make('li', '', value)));
      overview.append(list);
    });
    results.append(overview);

    const metrics = make('div', 'result-metrics');
    [
      ['Confirmed', summary.supported ?? summary.confirmed ?? 0],
      ['Needs review', summary.needs_review ?? 0],
      ['Questions', questionsList.length]
    ].forEach(([label, value]) => {
      const item = make('div');
      item.append(make('b', '', value), make('span', '', label));
      metrics.append(item);
    });
    results.append(metrics);

    const findingsHeading = make('div', 'result-top');
    findingsHeading.append(make('h3', '', 'Findings & source evidence'));
    findingsHeading.append(make('span', 'step', `${findingsList.length} ITEMS`));
    results.append(findingsHeading);
    const findings = make('div', 'result-findings');
    findingsList.forEach((finding) => {
      const item = make('article', 'finding');
      const content = make('div');
      const status = normalise(finding.status || 'needs review');
      content.append(make('span', `finding-status ${status.replaceAll(' ', '_')}`, status));
      content.append(make('h3', '', finding.label || finding.field || 'Finding'));
      content.append(make('p', '', finding.rationale || 'Review this item against the original request.'));
      if (finding.evidence) content.append(make('blockquote', '', `“${finding.evidence}”`));
      item.append(content);
      findings.append(item);
    });
    if (!findingsList.length) findings.append(make('p', 'muted', 'No findings were returned.'));
    results.append(findings);

    if (data.llm_analysis) {
      const ai = data.llm_analysis;
      const panel = make('section', 'ai-panel');
      panel.append(make('div', 'step', 'OPTIONAL AI-ASSISTED REVIEW'));
      panel.append(make('h3', '', 'A broader interpretation'));
      if (ai.project_type || ai.domain) panel.append(make('p', 'ai-item', `Project type: ${ai.project_type || 'Unclear'} · Domain: ${ai.domain || 'Unclear'}`));
      if (ai.project_summary) panel.append(make('p', 'ai-summary', ai.project_summary));
      const sections = [
        ['Likely deliverables · verify', ai.deliverables],
        ['Objectives', ai.objectives],
        ['User groups', ai.user_groups],
        ['Supported workflows', ai.workflows],
        ['Business rules', ai.business_rules],
        ['Data and information', ai.data_and_information],
        ['Integrations', ai.integrations],
        ['Constraints', ai.constraints],
        ['Explicitly out of scope', ai.out_of_scope],
        ['Quality requirements · verify these', ai.non_functional_requirements],
        ['Dependencies to confirm', ai.dependencies],
        ['Acceptance checks to confirm', ai.acceptance_criteria],
        ['Possible delivery stages · confirm', ai.delivery_stages],
        ['Open decisions', ai.open_decisions],
        ['Model-suggested requirements · verify these', (ai.requirements || []).map((r) => {
          if (typeof r === 'string') return r;
          return [r.requirement, normalise(r.status), r.evidence ? `Evidence: “${r.evidence}”` : ''].filter(Boolean).join(' — ');
        })],
        ['Assumptions to validate', ai.assumptions],
        ['Potential risks', ai.risks],
        ['AI-suggested clarification questions', (ai.clarification_questions || []).map((q) => `${q.priority || 'P2'} · ${q.text || ''}${q.why_it_matters ? ` — ${q.why_it_matters}` : ''}`)]
      ];
      sections.forEach(([heading, values]) => {
        if (!Array.isArray(values) || !values.length) return;
        panel.append(make('h4', '', heading));
        values.forEach((value) => panel.append(make('p', 'ai-item', `• ${typeof value === 'string' ? value : JSON.stringify(value)}`)));
      });
      panel.append(make('p', 'review-warning', ai.notice || 'AI output is a suggestion and requires human review.'));
      results.append(panel);
    }

    const questions = make('section', 'result-questions');
    const qHeader = make('div', 'result-top');
    qHeader.append(make('h3', '', 'Questions to take back to the client'));
    const copy = make('button', 'sample-button', 'Copy questions ↗');
    copy.type = 'button';
    copy.addEventListener('click', async () => {
      const content = questionsList.map((q, i) => `${i + 1}. ${typeof q === 'string' ? q : (q.text || q.question || '')}`).join('\n');
      try {
        await navigator.clipboard.writeText(content);
        copy.textContent = 'Copied ✓';
      } catch {
        copy.textContent = 'Copy unavailable';
      }
    });
    qHeader.append(copy);
    questions.append(qHeader);
    questionsList.forEach((question, index) => {
      const row = make('div', 'question-row');
      row.append(make('span', '', String(index + 1).padStart(2, '0')));
      row.append(make('p', '', typeof question === 'string' ? question : (question.text || question.question || 'Review this question')));
      if (typeof question === 'object' && question.why_it_matters) {
        row.append(make('small', 'question-reason', question.why_it_matters));
      }
      questions.append(row);
    });
    if (!questionsList.length) questions.append(make('p', 'muted', 'No clarification questions were returned.'));
    results.append(questions);

    if (data.llm_status === 'unavailable_fallback' || data.llm_status === 'not_configured') {
      results.append(make('p', 'notice', data.llm_status === 'not_configured' ? 'AI review was requested, but the server has no OpenAI API key configured. The evidence-first analysis is shown instead.' : 'AI review could not complete. The evidence-first analysis is shown instead; check the server logs using the request ID if this keeps happening.'));
    }
    results.append(make('p', 'review-warning', 'A strong brief is a starting point, not an approval. Verify every finding with the client before confirming project scope.'));

    if (isAuthenticated) {
      const save = make('button', 'button', 'Save this brief ↗');
      save.type = 'button';
      save.addEventListener('click', () => saveBrief(save));
      results.append(save);
    } else {
      const signIn = make('a', 'button', 'Sign in to save this brief ↗');
      signIn.href = '/login';
      results.append(signIn);
    }
    results.hidden = false;
    results.setAttribute('aria-live', 'polite');
    results.scrollIntoView({ behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'start' });
  }

  async function saveBrief(save) {
    const title = window.prompt('Give this brief a name:', 'New client brief');
    if (title === null) return;
    if (!title.trim()) {
      if (error) error.textContent = 'Enter a name before saving the brief.';
      return;
    }
    save.disabled = true;
    try {
      const response = await fetch('/api/workspace/briefs', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf },
        body: JSON.stringify({ title: title.trim(), request_text: input.value, analysis: latest })
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.message || 'Could not save this brief.');
      window.location.assign(payload.url);
    } catch (err) {
      if (error) error.textContent = err.message || 'Could not save this brief.';
      save.disabled = false;
    }
  }
})();

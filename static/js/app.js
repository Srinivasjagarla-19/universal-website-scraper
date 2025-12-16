(function () {
  const form = document.getElementById("scrape-form");
  const urlInput = document.getElementById("url-input");
  const button = document.getElementById("scrape-button");
  const spinner = document.querySelector(".btn-spinner");
  const alertContainer = document.getElementById("alert-container");
  const loadingIndicator = document.getElementById("loading-indicator");
  const resultsContainer = document.getElementById("results-container");
  const accordionEl = document.getElementById("sections-accordion");
  const jsonViewer = document.getElementById("json-viewer");
  const jsonCode = jsonViewer ? jsonViewer.querySelector("code") : null;
  const metaInfo = document.getElementById("meta-info");
  const downloadBtn = document.getElementById("download-json");

  let lastResult = null;

  function setLoading(isLoading) {
    button.disabled = isLoading;
    urlInput.disabled = isLoading;
    if (spinner) spinner.classList.toggle("d-none", !isLoading);
    loadingIndicator.classList.toggle("d-none", !isLoading);
  }

  function showAlert(message, type) {
    alertContainer.innerHTML = "";
    if (!message) return;
    const div = document.createElement("div");
    div.className = `alert ${type === "error" ? "alert-error" : "alert-info"} p-2 px-3 mb-0`;
    div.textContent = message;
    alertContainer.appendChild(div);
  }

  function renderResults(data) {
    if (!data || !data.result) {
      showAlert("Unexpected response from server.", "error");
      return;
    }
    lastResult = data.result;

    // Meta info
    const meta = lastResult.meta || {};
    metaInfo.textContent = meta.title
      ? `${meta.title} \u00b7 ${lastResult.sections.length} sections`
      : `${lastResult.sections.length} sections extracted`;

    // Sections accordion
    accordionEl.innerHTML = "";
    (lastResult.sections || []).forEach((section, index) => {
      const itemId = `section-${index}`;
      const headingId = `${itemId}-heading`;
      const collapseId = `${itemId}-collapse`;
      const divItem = document.createElement("div");
      divItem.className = "accordion-item";

      const buttonLabel = section.label || `Section ${index + 1}`;
      const sectionType = section.type || "unknown";

      divItem.innerHTML = `
        <h2 class="accordion-header" id="${headingId}">
          <button class="accordion-button collapsed" type="button" data-bs-toggle="collapse" data-bs-target="#${collapseId}" aria-expanded="false" aria-controls="${collapseId}">
            <span class="me-3">${buttonLabel}</span>
            <span class="ms-auto section-badge text-uppercase">${sectionType}</span>
          </button>
        </h2>
        <div id="${collapseId}" class="accordion-collapse collapse" aria-labelledby="${headingId}" data-bs-parent="#sections-accordion">
          <div class="accordion-body">
            <p class="mb-2 small text-muted"><strong>Source:</strong> ${section.sourceUrl || lastResult.url}</p>
            <pre class="json-viewer mb-0"><code class="json-code">${escapeHtml(
              JSON.stringify(section, null, 2)
            )}</code></pre>
          </div>
        </div>
      `;
      accordionEl.appendChild(divItem);
    });

    if (jsonCode) {
      jsonCode.textContent = JSON.stringify(lastResult, null, 2);
    }

    if (downloadBtn) {
      downloadBtn.classList.remove("d-none");
    }

    resultsContainer.classList.remove("d-none");
  }

  function escapeHtml(str) {
    return str
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  if (downloadBtn) {
    downloadBtn.addEventListener("click", () => {
      if (!lastResult) return;
      const blob = new Blob([JSON.stringify({ result: lastResult }, null, 2)], {
        type: "application/json",
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "scrape-result.json";
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    });
  }

  if (form) {
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const url = urlInput.value.trim();
      if (!url) {
        showAlert("Please enter a URL.", "error");
        return;
      }
      showAlert("", "info");
      resultsContainer.classList.add("d-none");

      try {
        setLoading(true);
        const resp = await fetch("/scrape", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({ url }),
        });

        const data = await resp.json();
        if (!resp.ok) {
          const msg =
            data && data.result && data.result.errors && data.result.errors[0]
              ? data.result.errors[0].message
              : "Scrape failed.";
          showAlert(msg, "error");
        } else {
          showAlert("Scrape completed.", "info");
          renderResults(data);
        }
      } catch (err) {
        console.error(err);
        showAlert("Network error while calling /scrape.", "error");
      } finally {
        setLoading(false);
      }
    });
  }
})();

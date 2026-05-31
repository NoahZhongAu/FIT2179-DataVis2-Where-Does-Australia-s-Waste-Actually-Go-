/**
 * charts.js
 * ---------
 * Reusable helper for embedding Vega-Lite specs into the page.
 * Uses vegaEmbed (loaded via CDN in index.html).
 */

/**
 * Embed a Vega-Lite chart into a container element.
 *
 * @param {string} containerId  - The id of the target <div>.
 * @param {string} specPath     - Relative path to the .vg.json spec file.
 */
function embedChart(containerId, specPath) {
  var container = document.getElementById(containerId);
  if (!container) {
    console.warn("embedChart: container #" + containerId + " not found.");
    return;
  }

  // Fetch the spec, then embed it. Return the promise so callers can
  // attach interaction handlers to the resulting view if needed.
  return vegaEmbed("#" + containerId, specPath, {
    actions: false,   // hide export/source/editor links
    renderer: "svg"   // SVG for crisp rendering; change to "canvas" if needed
  })
    .catch(function (error) {
      // Show a user-friendly error message inside the container
      container.innerHTML =
        '<p class="chart-error">' +
        "Could not load chart <strong>" + specPath + "</strong>.<br>" +
        "Error: " + error.message +
        "</p>";
      console.error("embedChart error for #" + containerId + ":", error);
      throw error;
    });
}

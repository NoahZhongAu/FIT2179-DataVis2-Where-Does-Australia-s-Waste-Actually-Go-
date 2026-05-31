/**
 * main.js
 * -------
 * Loads every Vega-Lite chart into the page once the DOM is ready.
 * Each call maps a container id to its spec file in the specs/ folder.
 */

document.addEventListener("DOMContentLoaded", function () {

  // Section 1 – The national picture
  // KPI overview is now static HTML cards; no Vega-Lite embed needed.
  embedChart("waffle-recovery-disposal","specs/waffle_recovery_disposal.vg.json");
  embedChart("national-trend",          "specs/national_trend.vg.json");

  // Section 2 – Where waste is generated
  embedChart("waste-map",               "specs/waste_map.vg.json");
  embedChart("waste-recovery-scatter",  "specs/waste_recovery_scatter.vg.json");

  // Parallel coordinates: wire the HTML pill controls to the chart's
  // `focus_state` parameter so each pill focuses one jurisdiction and
  // "Show all" resets the view.
  var parallelPromise = embedChart(
    "state-parallel-coordinates",
    "specs/state_parallel_coordinates.vg.json"
  );
  if (parallelPromise && typeof parallelPromise.then === "function") {
    parallelPromise.then(function (result) {
      var pills = document.getElementById("state-parallel-pills");
      if (!pills || !result || !result.view) return;

      pills.addEventListener("click", function (event) {
        var btn = event.target.closest(".state-pill");
        if (!btn || !pills.contains(btn)) return;

        var nextState = btn.getAttribute("data-state") || "All";

        // Update active styling + ARIA state on the pill row.
        var allPills = pills.querySelectorAll(".state-pill");
        for (var i = 0; i < allPills.length; i++) {
          var isActive = allPills[i] === btn;
          allPills[i].classList.toggle("is-active", isActive);
          allPills[i].setAttribute("aria-pressed", isActive ? "true" : "false");
        }

        // Push the new value into the Vega-Lite param.
        result.view.signal("focus_state", nextState).run();
      });
    });
  }

  // Section 3 – What waste is made of
  embedChart("material-treemap",        "specs/material_treemap.vg.json");
  embedChart("state-material-heatmap",  "specs/state_material_heatmap.vg.json");
  embedChart("material-recovery-distribution","specs/material_recovery_distribution.vg.json");
  // Material trends overview: wire the multi-select pill row to the chart's
  // `focus_set` (array of selected materials) and `show_all` (boolean) params.
  // "Show all" sets show_all=true and clears the selection; "Highlight main
  // streams" returns to the default highlighted-main-streams view; each
  // material pill toggles its category in the focus_set array.
  var trendPromise = embedChart(
    "material-trend-overview",
    "specs/material_trend_overview.vg.json"
  );
  if (trendPromise && typeof trendPromise.then === "function") {
    trendPromise.then(function (result) {
      var pills = document.getElementById("material-trend-pills");
      if (!pills || !result || !result.view) return;

      var view = result.view;
      var state = { focusSet: [], showAll: false };

      function syncSignals() {
        view
          .signal("focus_set", state.focusSet.slice())
          .signal("show_all", state.showAll)
          .run();
        syncUi();
      }

      function syncUi() {
        var allPills = pills.querySelectorAll(".state-pill");
        for (var i = 0; i < allPills.length; i++) {
          var btn = allPills[i];
          var action = btn.getAttribute("data-action");
          var material = btn.getAttribute("data-material");
          var isActive = false;
          if (action === "show-all") {
            isActive = state.showAll;
          } else if (action === "highlight-main") {
            isActive = !state.showAll && state.focusSet.length === 0;
          } else if (material) {
            isActive = !state.showAll && state.focusSet.indexOf(material) >= 0;
          }
          btn.classList.toggle("is-active", isActive);
          btn.setAttribute("aria-pressed", isActive ? "true" : "false");
        }
      }

      pills.addEventListener("click", function (event) {
        var btn = event.target.closest(".state-pill");
        if (!btn || !pills.contains(btn)) return;

        var action = btn.getAttribute("data-action");
        var material = btn.getAttribute("data-material");

        if (action === "show-all") {
          state.showAll = true;
          state.focusSet = [];
        } else if (action === "highlight-main") {
          state.showAll = false;
          state.focusSet = [];
        } else if (material) {
          state.showAll = false;
          var idx = state.focusSet.indexOf(material);
          if (idx >= 0) state.focusSet.splice(idx, 1);
          else state.focusSet.push(material);
        } else {
          return;
        }

        syncSignals();
      });

      // Initial paint: reflect the default state ("Highlight main streams" active).
      syncUi();
    });
  }

  // Section 4 – Where waste ends up
  // Stacked area: wire the fate pill row to the chart's `focus_fate` param.
  // "Show all" returns to the full stack; any individual fate pill highlights
  // that layer while the others fade.
  var fatePromise = embedChart("stacked-area-fate", "specs/stacked_area_fate.vg.json");
  if (fatePromise && typeof fatePromise.then === "function") {
    fatePromise.then(function (result) {
      var pills = document.getElementById("fate-pills");
      if (!pills || !result || !result.view) return;

      pills.addEventListener("click", function (event) {
        var btn = event.target.closest(".state-pill");
        if (!btn || !pills.contains(btn)) return;

        var nextFate = btn.getAttribute("data-fate") || "Show all";

        var allPills = pills.querySelectorAll(".state-pill");
        for (var i = 0; i < allPills.length; i++) {
          var active = allPills[i] === btn;
          allPills[i].classList.toggle("is-active", active);
          allPills[i].setAttribute("aria-pressed", active ? "true" : "false");
        }

        result.view.signal("focus_fate", nextFate).run();
      });
    });
  }

  // Waste flow stacked bar: wire two pill rows to the chart's `focus_source`
  // and `focus_fate` params. Each row is single-select; "Show all"-style
  // pills reset that axis. Selecting both highlights only the intersecting
  // segment.
  var flowPromise = embedChart("waste-flow", "specs/waste_flow.vg.json");
  if (flowPromise && typeof flowPromise.then === "function") {
    flowPromise.then(function (result) {
      if (!result || !result.view) return;
      var view = result.view;

      function bindRow(rootId, signalName, dataAttr) {
        var root = document.getElementById(rootId);
        if (!root) return;
        root.addEventListener("click", function (event) {
          var btn = event.target.closest(".state-pill");
          if (!btn || !root.contains(btn)) return;
          var next = btn.getAttribute("data-" + dataAttr) || "Show all";

          var allPills = root.querySelectorAll(".state-pill");
          for (var i = 0; i < allPills.length; i++) {
            var active = allPills[i] === btn;
            allPills[i].classList.toggle("is-active", active);
            allPills[i].setAttribute("aria-pressed", active ? "true" : "false");
          }

          view.signal(signalName, next).run();
        });
      }

      bindRow("waste-flow-source-pills", "focus_source", "source");
      bindRow("waste-flow-fate-pills", "focus_fate", "fate");
    });
  }

  // Section 5 – Who is improving?
  // Bump chart: wire the state pill row to the chart's `focus_set` array
  // and `show_all` boolean. Pills are multi-select; "Show all" resets,
  // toggling the last selected state off also resets to show-all.
  var bumpPromise = embedChart(
    "state-recovery-bump-chart",
    "specs/state_recovery_bump_chart.vg.json"
  );
  if (bumpPromise && typeof bumpPromise.then === "function") {
    bumpPromise.then(function (result) {
      var pills = document.getElementById("bump-state-pills");
      if (!pills || !result || !result.view) return;

      var view = result.view;
      var state = { focusSet: [], showAll: true };

      function syncSignals() {
        view
          .signal("focus_set", state.focusSet.slice())
          .signal("show_all", state.showAll)
          .run();
        syncUi();
      }

      function syncUi() {
        var allPills = pills.querySelectorAll(".state-pill");
        for (var i = 0; i < allPills.length; i++) {
          var btn = allPills[i];
          var action = btn.getAttribute("data-action");
          var stateCode = btn.getAttribute("data-state");
          var isActive = false;
          if (action === "show-all") {
            isActive = state.showAll;
          } else if (stateCode) {
            isActive = !state.showAll && state.focusSet.indexOf(stateCode) >= 0;
          }
          btn.classList.toggle("is-active", isActive);
          btn.setAttribute("aria-pressed", isActive ? "true" : "false");
        }
      }

      pills.addEventListener("click", function (event) {
        var btn = event.target.closest(".state-pill");
        if (!btn || !pills.contains(btn)) return;

        var action = btn.getAttribute("data-action");
        var stateCode = btn.getAttribute("data-state");

        if (action === "show-all") {
          state.showAll = true;
          state.focusSet = [];
        } else if (stateCode) {
          var idx = state.focusSet.indexOf(stateCode);
          if (idx >= 0) state.focusSet.splice(idx, 1);
          else state.focusSet.push(stateCode);
          state.showAll = state.focusSet.length === 0;
        } else {
          return;
        }

        syncSignals();
      });

      syncUi();
    });
  }

  // Recovery dumbbell: wire the state pill row to the chart's `focus_state`
  // single-select param. "Show all" returns to the full view.
  var dumbbellPromise = embedChart(
    "recovery-dumbbell",
    "specs/recovery_dumbbell.vg.json"
  );
  if (dumbbellPromise && typeof dumbbellPromise.then === "function") {
    dumbbellPromise.then(function (result) {
      var pills = document.getElementById("dumbbell-state-pills");
      if (!pills || !result || !result.view) return;

      pills.addEventListener("click", function (event) {
        var btn = event.target.closest(".state-pill");
        if (!btn || !pills.contains(btn)) return;

        var nextState = btn.getAttribute("data-state") || "Show all";

        var allPills = pills.querySelectorAll(".state-pill");
        for (var i = 0; i < allPills.length; i++) {
          var active = allPills[i] === btn;
          allPills[i].classList.toggle("is-active", active);
          allPills[i].setAttribute("aria-pressed", active ? "true" : "false");
        }

        result.view.signal("focus_state", nextState).run();
      });
    });
  }

});

// Filters the generated talks list by the "tag" and "match" URL parameters.
(function () {
  var clickHandler;
  var popstateHandler;

  function init() {
    if (clickHandler) {
      document.removeEventListener("click", clickHandler);
      window.removeEventListener("popstate", popstateHandler);
    }
    var sections = Array.prototype.slice.call(
      document.querySelectorAll(".md-content ul.talk-list")
    );
    if (!sections.length) {
      return;
    }

    sections.forEach(function (section) {
      var more = section.nextElementSibling;
      var button = more && more.classList.contains("talk-more") &&
        more.querySelector(".talk-more-toggle");
      if (button) {
        button.addEventListener("click", function () {
          var expanded = button.getAttribute("aria-expanded") !== "true";
          button.setAttribute("aria-expanded", String(expanded));
          button.textContent = expanded ? "Fewer talks" : "More talks";
          apply();
        });
      }
    });

    //var bar = document.createElement("div");
    //bar.className = "talk-filter";
    //var title = document.querySelector(".md-content h1");
    //title.parentNode.insertBefore(bar, title.nextSibling);

    var cloud = document.querySelector(".talk-tag-cloud");
    var toggle = cloud.querySelector(".talk-tags-toggle");
    if (!toggle) {
      toggle = document.createElement("button");
      toggle.type = "button";
      toggle.className = "talk-details talk-tags-toggle";
      toggle.textContent = "+";
      toggle.setAttribute("aria-expanded", "false");
      cloud.appendChild(toggle);
    }
    toggle.title = "Show all tags and match options";
    var label = document.createElement("label");
    label.className = "talk-filter-mode";
    label.hidden = true;
    label.textContent = "Match tags: ";
    var modeSelect = document.createElement("select");
    [["all", "All (AND)"], ["any", "Any (OR)"]].forEach(function (option) {
      var element = document.createElement("option");
      element.value = option[0];
      element.textContent = option[1];
      modeSelect.appendChild(element);
    });
    label.appendChild(modeSelect);
    cloud.insertBefore(label, toggle.nextSibling);
    //var summary = document.createElement("span");
    //summary.setAttribute("aria-live", "polite");
    //bar.appendChild(summary);
    //var clear = document.createElement("a");
    //clear.textContent = "Show all talks";
    bar.appendChild(clear);

    function currentFilter() {
      var params = new URLSearchParams(window.location.search);
      return {
        tags: params.getAll("tag").filter(function (tag, index, tags) {
          return tag && tags.indexOf(tag) === index;
        }),
        mode: params.get("match") === "any" ? "any" : "all"
      };
    }

    function filterUrl(tags, mode) {
      var url = new URL(window.location.href);
      url.searchParams.delete("tag");
      url.searchParams.delete("match");
      tags.forEach(function (tag) { url.searchParams.append("tag", tag); });
      if (mode === "any") {
        url.searchParams.set("match", mode);
      }
      return url.pathname + url.search + url.hash;
    }

    function navigate(url) {
      history.pushState(null, "", url);
      apply();
    }

    function apply() {
      var filter = currentFilter();
      var tags = filter.tags;
      sections.forEach(function (section) {
        var more = section.nextElementSibling;
        var button = more && more.classList.contains("talk-more") &&
          more.querySelector(".talk-more-toggle");
        var expanded = button && button.getAttribute("aria-expanded") === "true";
        var hasMatches = false;
        var hasCollapsedMatches = false;
        section.querySelectorAll("li.talk-item").forEach(function (li) {
          var itemTags = Array.prototype.map.call(
            li.querySelectorAll("a.talk-tag[data-tag]"),
            function (a) { return a.dataset.tag; }
          );
          var matches = !tags.length || (filter.mode === "any"
            ? tags.some(function (tag) { return itemTags.indexOf(tag) !== -1; })
            : tags.every(function (tag) { return itemTags.indexOf(tag) !== -1; }));
          var collapsed = li.hasAttribute("data-collapsed");
          hasMatches = hasMatches || matches;
          hasCollapsedMatches = hasCollapsedMatches || (matches && collapsed);
          li.hidden = !matches || (collapsed && !expanded);
        });
        section.hidden = !hasMatches;
        if (button) {
          more.hidden = !hasCollapsedMatches;
        }

        var preceding = section.previousElementSibling;
        while (preceding && preceding.tagName !== "H1" && preceding.tagName !== "H2" &&
               !preceding.classList.contains("talk-list")) {
          if (preceding.tagName === "BLOCKQUOTE") {
            preceding.hidden = !hasMatches;
          }
          preceding = preceding.previousElementSibling;
        }
        if (preceding && preceding.tagName === "H2") {
          preceding.hidden = !hasMatches;
        }
      });
      document.querySelectorAll(".md-content a.talk-tag").forEach(function (a) {
        var selected = tags.indexOf(a.dataset.tag) !== -1;
        a.classList.toggle("active", selected);
        a.setAttribute("aria-label", (selected ? "Remove tag: " : "Add tag: ") + a.dataset.tag);
        var next = selected
          ? tags.filter(function (tag) { return tag !== a.dataset.tag; })
          : tags.concat(a.dataset.tag);
        a.href = filterUrl(next, filter.mode);
      });

      modeSelect.value = filter.mode;
      //summary.textContent = tags.length
      //  ? "Showing talks tagged " + tags.join(filter.mode === "any" ? " OR " : " AND ") + " \u00b7 "
      //  : "Select tags below to add or remove filters. ";
      clear.hidden = !tags.length;
      clear.href = filterUrl([], "all");
      if (Array.prototype.some.call(
        cloud.querySelectorAll(".talk-tag-extra"),
        function (a) { return tags.indexOf(a.dataset.tag) !== -1; }
      )) {
        setExpanded(true);
      }
    }

    modeSelect.addEventListener("change", function () {
      navigate(filterUrl(currentFilter().tags, modeSelect.value));
    });
    clear.addEventListener("click", function (e) {
      if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button !== 0) {
        return;
      }
      e.preventDefault();
      navigate(clear.getAttribute("href"));
    });
    clickHandler = function (e) {
      var a = e.target.closest && e.target.closest("a.talk-tag[data-tag]");
      if (!a || e.defaultPrevented || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button !== 0) {
        return;
      }
      e.preventDefault();
      var open = a.closest("dialog");
      if (open && open.open) {
        open.close();
      }
      navigate(a.getAttribute("href"));
    };
    document.addEventListener("click", clickHandler);
    function setExpanded(expanded) {
      cloud.classList.toggle("expanded", expanded);
      toggle.setAttribute("aria-expanded", expanded);
      toggle.textContent = expanded ? "\u2212" : "+";
      toggle.title = expanded ? "Show fewer tags and match options" : "Show all tags and match options";
      label.hidden = !expanded;
    }
    toggle.addEventListener("click", function () {
      setExpanded(!cloud.classList.contains("expanded"));
    });
    popstateHandler = apply;
    window.addEventListener("popstate", popstateHandler);
    apply();
  }

  if (typeof document$ !== "undefined") {
    document$.subscribe(init);
  } else if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();

// Talk details popups
document.addEventListener("click", function (e) {
  var open = e.target.closest && e.target.closest("[data-talk-dialog]");
  if (open) {
    var dialog = document.getElementById(open.dataset.talkDialog);
    if (dialog && dialog.showModal) {
      dialog.showModal();
    }
    return;
  }
  if (e.target.closest && e.target.closest(".talk-dialog-close")) {
    e.target.closest("dialog").close();
    return;
  }
  if (e.target.tagName === "DIALOG" && e.target.classList.contains("talk-dialog")) {
    e.target.close();
  }
});

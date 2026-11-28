(function () {
  var KEY = "mc-hud";

  function on() {
    return document.documentElement.classList.contains("cp-hud");
  }

  function apply(enabled) {
    document.documentElement.classList.toggle("cp-hud", enabled);
    var button = document.getElementById("cp-hud-toggle");
    if (button) button.setAttribute("aria-pressed", enabled ? "true" : "false");
  }

  function mount() {
    var footer = document.querySelector("#footer #style");
    if (!footer) return false;
    if (document.getElementById("cp-hud-toggle")) return true;
    var button = document.createElement("button");
    button.id = "cp-hud-toggle";
    button.type = "button";
    button.textContent = "HUD";
    button.addEventListener("click", function () {
      var enabled = !on();
      apply(enabled);
      try {
        localStorage.setItem(KEY, enabled ? "1" : "0");
      } catch (e) {}
    });
    footer.insertBefore(button, footer.firstChild);
    var stored = null;
    try {
      stored = localStorage.getItem(KEY);
    } catch (e) {}
    apply(stored === null ? true : stored === "1");
    return true;
  }

  function wait() {
    if (mount()) return;
    var tries = 0;
    var timer = setInterval(function () {
      tries += 1;
      if (mount() || tries > 40) clearInterval(timer);
    }, 250);
  }

  function noteList(title, items) {
    var block = document.createElement("div");
    var label = document.createElement("div");
    label.className = "service-note-label";
    label.textContent = title;
    var list = document.createElement("ul");
    for (var i = 0; i < items.length; i++) {
      var item = document.createElement("li");
      item.textContent = items[i];
      list.appendChild(item);
    }
    block.appendChild(label);
    block.appendChild(list);
    return block;
  }

  function placeNotes() {
    var card = document.querySelector('li.service[data-name="TorrServer"]');
    if (!card || !card.parentElement) return;
    if (card.parentElement.querySelector(":scope > li.stream-notes")) return;
    var box = document.createElement("li");
    box.className = "stream-notes service-card";
    var inner = document.createElement("div");
    inner.className = "service-notes";
    inner.appendChild(noteList("Save on this device", [
      "Open the title",
      "Click Open link",
      "Watch offline in VLC or another player",
    ]));
    inner.appendChild(noteList("Play using VLC", [
      "Open Settings, then Players",
      "Turn on Prompt to open video in VLC",
      "Use the VLC button on the file",
    ]));
    box.appendChild(inner);
    card.insertAdjacentElement("afterend", box);
  }

  var OPTIONAL = {
    Seerr: "seerr",
    Jellyfin: "jellyfin",
    Sonarr: "sonarr",
    Radarr: "radarr",
    Prowlarr: "prowlarr",
    Transmission: "transmission",
  };

  function installerBase() {
    return location.protocol + "//" + location.hostname + ":8780";
  }

  function placeInstallButtons() {
    var cards = document.querySelectorAll("li.service[data-name]");
    for (var i = 0; i < cards.length; i++) {
      var card = cards[i];
      var id = OPTIONAL[card.getAttribute("data-name")];
      if (!id || card.querySelector(".card-install")) continue;
      var button = document.createElement("button");
      button.type = "button";
      button.className = "card-install";
      button.textContent = "Install";
      button.dataset.app = id;
      button.addEventListener("click", function (event) {
        event.preventDefault();
        event.stopPropagation();
        var target = event.currentTarget;
        target.disabled = true;
        target.textContent = "Installing";
        fetch(installerBase() + "/install/" + target.dataset.app, { method: "POST" })
          .then(function (response) { return response.json(); })
          .then(function (body) {
            applyStatus(body);
            if (!body.ok) {
              target.disabled = false;
              target.textContent = "Install";
            }
          })
          .catch(function () {
            target.disabled = false;
            target.textContent = "Install";
          });
      });
      card.appendChild(button);
    }
  }

  function applyStatus(body) {
    var buttons = document.querySelectorAll(".card-install");
    for (var i = 0; i < buttons.length; i++) {
      var button = buttons[i];
      if (body[button.dataset.app]) {
        button.disabled = true;
        button.textContent = "Installed";
      }
    }
  }

  function refreshStatus() {
    fetch(installerBase() + "/status")
      .then(function (response) { return response.json(); })
      .then(applyStatus)
      .catch(function () {});
  }

  function paint() {
    placeNotes();
    placeInstallButtons();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", wait);
  } else {
    wait();
  }

  paint();
  refreshStatus();
  new MutationObserver(paint).observe(document.documentElement, {
    childList: true,
    subtree: true,
  });
})();

(function () {
  function can(type) {
    var answer = document.createElement("video").canPlayType(type);
    return answer === "probably" || answer === "maybe";
  }
  function hevcOk() {
    return (
      can('video/mp4; codecs="hvc1.1.6.L120.B0"') ||
      can('video/mp4; codecs="hvc1.1.6.L93.B0"') ||
      can('video/mp4; codecs="hvc1.1.6.L120.90"') ||
      can('video/mp4; codecs="hev1.1.6.L120.90"')
    );
  }
  function hideMediaSource() {
    ["MediaSource", "WebKitMediaSource", "ManagedMediaSource"].forEach(function (name) {
      try {
        Object.defineProperty(window, name, {
          configurable: true,
          get: function () { return undefined; },
        });
      } catch (e) {}
    });
  }
  if (hevcOk() && (can("application/vnd.apple.mpegurl") || can("application/x-mpegURL"))) {
    hideMediaSource();
    return;
  }

  var re = /\/gst\/([0-9a-f]{40})\/master\.m3u8\?([^#]*)/i;
  function rewrite(url) {
    var text = String(url);
    var match = text.match(re);
    if (!match) return text;
    var params = new URLSearchParams(match[2]);
    var index = params.get("index") || "1";
    var audio = params.get("audio") || "0";
    var next = "/fallback/" + match[1] + "/" + encodeURIComponent(index) + "/" + encodeURIComponent(audio) + "/master.m3u8";
    return text.slice(0, match.index) + next + text.slice(match.index + match[0].length);
  }

  var origFetch = window.fetch;
  if (origFetch) {
    window.fetch = function (input, init) {
      if (typeof input === "string") input = rewrite(input);
      else if (input && input.url) {
        var next = rewrite(input.url);
        if (next !== input.url) input = new Request(next, input);
      }
      return origFetch.call(this, input, init);
    };
  }

  var origOpen = XMLHttpRequest.prototype.open;
  XMLHttpRequest.prototype.open = function (method, url) {
    var args = Array.prototype.slice.call(arguments);
    args[1] = rewrite(url);
    return origOpen.apply(this, args);
  };
})();

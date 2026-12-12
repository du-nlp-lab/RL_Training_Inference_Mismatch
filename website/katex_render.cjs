// Render a batch of TeX snippets to HTML with KaTeX, at build time.
// stdin : JSON  [{"tex": "...", "display": true|false}, ...]
// stdout: JSON  [{"html": "...", "error": null|"message"}, ...]
// Uses the KaTeX copy vendored in website/static/vendor/katex (path passed in KATEX_JS by build.py),
// so the build needs Node but no npm install, and the page's CSS/fonts always match the renderer.
const path = require("path");
const katex = require(process.env.KATEX_JS ||
  path.join(__dirname, "static", "vendor", "katex", "katex.min.js"));

let input = "";
process.stdin.setEncoding("utf8");
process.stdin.on("data", (chunk) => (input += chunk));
process.stdin.on("end", () => {
  const out = JSON.parse(input).map(({ tex, display }) => {
    const opts = { displayMode: display, strict: "ignore", trust: false, output: "htmlAndMathml" };
    try {
      return { html: katex.renderToString(tex, { ...opts, throwOnError: true }), error: null };
    } catch (err) {
      // render in red instead of failing; build.py reports the error (and --strict fails)
      return { html: katex.renderToString(tex, { ...opts, throwOnError: false }), error: String(err.message || err) };
    }
  });
  process.stdout.write(JSON.stringify(out));
});

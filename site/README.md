# Project website

Run `python3 site/build.py` followed by `python3 site/check.py` at the repository root with Python 3.11 or newer. The builder replaces the generated `build/site` directory. To preview, run `python3 -m http.server 8000 --directory build/site` and open <http://localhost:8000/>.

The shared page templates use `[[English||中文]]` for inline translations. Python’s `string.Template` supplies named fields. Use `$$` for a literal dollar sign. The longer article lives in `essay.en.html` and `essay.zh.html`. Keep section IDs aligned for language switching.

The chart and article table use the checked-in [v0.2.0 samples](../bench/simd-samples.csv). The build verifies all 480 measurements, repetitions and expected aggregate counts. When changing the dataset, update the release, methodology, article and social preview together. The visuals run in JavaScript. They use the browser to illustrate set operations and the proof conditions. Run `make check` for actual Rattle and AnTT checks.

[GitHub Actions](../.github/workflows/pages.yml) validates changes on pull requests. Only `main` can deploy the generated files to GitHub Pages. The published URL is <https://onlymyrailgun.github.io/rattle-roaringbitmap/>.

The site serves the Latin subsets of Space Grotesk and DM Sans from Fontsource Variable 5.3.1, and IBM Plex Mono Medium from Fontsource 5.3.2. The fonts retain their [SIL Open Font License notices](assets/fonts/). Chinese text uses the reader’s system fonts.

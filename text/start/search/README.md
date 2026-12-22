# The Where Do I Start? search

`assets/start-rank.js` picks the cards, in the reader's browser. Its opening comment gives the rules. It reads:

- `words.json`: the words and phrases that point to each situation (`tags`), the words that mean danger, the words that say something about the person (`lens`: word, group, point), and lists of words that need care: everyday words that never bring up a danger card alone, words that mean two things (`weak_lens`), and phrases that sound like danger but are not (`not_danger`).
- `phrases.tsv`: 1,041 made-up phrases of the kind a person might type, each with its card. The page counts from these how much each word says about each situation.
- `tests.tsv`: 324 phrases with the card that should come first.

`node tools/check_start.js` runs both lists. On December 22, 2026: 318 of the 324 tests passed; 794 of the 1,041 phrases brought up the right card first; every phrase about danger brought up a danger card among the first three, and kept the main danger card there with any one choice about the person, between two stops of a slider too. The phrases were used to tune the search, so those numbers flatter it. On phrases it had never seen, the right card came first 58 times in 100 for danger and 41 in 100 for other problems, and a danger card was in the first three for every danger phrase. That is why the page shows three cards, keeps the danger numbers at the top of the page, and points to the finder and the whole list.

All the phrases were written for this purpose. None comes from a real person or from the site: the site records nothing.

# Long prose (books, documents, subtitles, pasted text)

Why: translated piece by piece, a book lost who is speaking, and names changed from page to page. How other tools do it was studied on
2026-12-30 in their source code (TranslateBooksWithLLMs, Tolmach, bilingual_book_maker, LinguaGacha, epub-translator, the DelTA paper): they
all send earlier text along, collect names from the whole book, and check the answer and ask again.

1. **A language model translates files and pasted text** when one that knows the languages is downloaded (`books.translator = natural`).
   The page says which one, offers the download when it is missing, and can be set to "As on the Translate page". Comics keep the
   translator of the Translate page: their text is read from pictures, in short lines.
2. **Earlier pieces go along** as pairs, in reading order, also the ones translated on an earlier day. They grow to 16 and are then cut
   to the last 4, so the model keeps what it has read and a long history costs hardly any time. Never more than 45 % of its memory.
3. **Pieces of up to 250 Japanese or Chinese letters, 600 others**, whole sentences, never across paragraphs. quickmt and Sugoi keep
   short pieces: they are made for single sentences.
4. **Each answer is checked**: missing, repeating itself, far too short, a number over 100 lost, or the same as the piece before. Then it is
   asked again without the history, then sentence by sentence. A doubtful answer is kept when there is no better one, but does not go
   along with the next pieces.
   Sentences that never got an answer stay as they were, are counted as not translated, and are tried again on the next run.
5. **A failed request costs one piece.** Three in a row end the file with the reason. "Use online when local fails" works here too.

Not built: a list of names learned from the translations (built and measured on nine passages of 1,000 to 14,000 letters: +1.20 chrF++ with
it, +1.22 without; the earlier pieces already keep names steady. The user's own name lists are used), a summary of the book, a second pass that improves the text (both need a big model).

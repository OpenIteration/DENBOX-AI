"""Which requests ask for a file to be made. A format word that is only mentioned, a question about one and a request for
code are answered in the chat; in a copy without the picture and video engines none of them is refused. No model is loaded."""
import json, os, pathlib, runpy, shutil, subprocess, sys, tempfile, types
explicit = runpy.run_path('resolve.py')['explicit']
wrong = []
def check(want, *asks):
    for q in asks:
        got = explicit(q)
        if got != want: wrong.append((q, want, got))

# Writing about a picture or a video, and questions that only mention one.
check([], 'Write a script for a YouTube video about bees', 'Write a caption for this image', 'Make my video script longer',
      'Give me ideas for a short video', 'Can you give me feedback on this image?', 'Write an email asking the team to watch the video',
      'Save this: my video is due Friday', 'Change the tone of the video description', 'Can you give me tips for a video job interview?',
      'How can I change the profile image on Facebook?', 'Can you give me the text in this image?', 'How do I make a video call on my iPhone?',
      'What should I write in the description of my YouTube video?', 'Give me a title for my holiday video.',
      'Write a message to my son about how much time he spends on video games.', 'Write a longer intro for my podcast clip',
      'Write a longer description of the video game Tetris', 'Can you make a video call?', 'Make a video script about bees',
      'Make video calls work again', 'Make image quality better', 'Give me tips on pivot tables in Excel')
# Questions, existing files and code.
check([], 'Write a function to parse HTML in Python', 'How can I make a website for my shop?', 'Is it safe to save passwords in a csv?',
      'Summarise this pdf and write three questions', 'How do I create a zip file in the terminal?',
      'What is the best way to create a PDF from my notes?', 'Write a cover email for the attached pdf',
      'Write a SQL query to export the orders table to csv', 'How do I make a website?',
      'Is it safe to give my bank details on a website?', 'How do I change my zip code with the bank?', 'How do I create a PDF on my Mac?',
      'How do I write a good presentation?', 'How can I save music from a CD?', 'Write a Python script that makes a PDF',
      'Give me the HTML code for a button', 'Change my zip code')
# Still asked for: the format is the thing being made.
for want, asks in [
    (['mp4'], ['Create video of a cat', 'Make video: ocean waves at night', 'Make a video with music']), (['png'], ['Generate image of a sunset', 'Create illustration of a tree']),
    (['pptx'], ['Make presentation about bees']), (['xlsx'], ['Create spreadsheet for my budget']),
    (['pdf'], ['Create a PDF summary of the meeting', 'Please give me a PDF copy of the letter', 'Give me the report in PDF', 'Send me the list, and save it in PDF format.']),
    (['png'], ['Create an illustration of a red fox', 'Make an image of a cat', 'Can you generate an image of the sea?', 'Draw an illustration of a tree', 'Make me a png of a logo']),
    (['mp4'], ['Make a short video of waves', 'Create a 10 second video of rain', 'Make a video of a snake game', 'Please make me a video clip of a train', 'Could you make a video about bees?']),
    (['pdf'], ['Make a PDF about chess games', 'Draft a PDF about my rent', 'Save it as a PDF', 'Can you make this a PDF?', 'Write my letter and export it as a PDF', 'Make a crossword puzzle as a PDF', 'Make a PDF report of the sales figures', 'I moved house. Make a one page PDF about it.']),
    (['docx'], ['Create a Word document about my trip', 'Put this into a Word document']),
    (['pptx'], ['Make a PowerPoint presentation about bees', 'Create a presentation on the water cycle']),
    (['xlsx'], ['Create a spreadsheet of my expenses', 'Make me an Excel spreadsheet']),
    (['html'], ['Make me a snake game I can play', 'Build a website for my bakery', 'Create a web app for habits', 'Build a quiz about planets', 'Make a simple HTML page for my cafe']),
    (['json'], ['Create a JSON file with x']), (['txt'], ['Make a text file', 'Save the list to a text file']), (['md'], ['Save this as a markdown file']),
    (['csv'], ['Export my notes as CSV', 'Generate a CSV of the planets']), (['music'], ['Make some calm music', 'Make music']),
    (['zip'], ['Make a zip of the article']),
    (['pdf', 'docx'], ['Make a PDF and a Word document about my garden', 'Export the report as a PDF and a DOCX']),
]:
    check(want, *asks)

# A game or quiz makes a page only when it is the thing to be made; writing that only mentions one is left to the model.
check([], 'Make me a list of board games for two players', 'Create a grocery list for game night', 'Make a study plan for a quiz', 'Write an email asking for a refund for the puzzle I ordered',
      'Create a workshop agenda with a simulation exercise', 'Make a budget for my puzzle shop', 'Design a training plan with a few games', 'Make a game plan', 'Create 10 quiz questions', 'Make a game night invitation')
check(['html'], 'Make a snake game', 'Make me a tic-tac-toe game please', 'Code a quiz', 'Create a game of snake', 'Build a flight simulator', 'Make me my own memory game now', 'Build a quiz app', 'Make me a fun little puzzle game for kids')

assert not wrong, '\n'.join('%r: expected %s, got %s' % w for w in wrong)

# "Save that as a PDF" asks for the answer before as a file, and nothing else does.
words = runpy.run_path('resolve.py')
for kind, asks in (('pdf', ('Save it as a PDF', 'Save that as a PDF please.', 'Can you make this a PDF?', 'Export the last answer to PDF', 'Turn that into a PDF', 'Now as a PDF too', 'Save as PDF')),
                   ('docx', ('Save that as a Word file', 'Put this into a Word document', 'Give me that as a docx', 'Great, now save your answer as a Word document', 'Convert it to Word')),
                   ('', ('Make a PDF', 'Save it as a text file', 'Write a PDF about bees', 'Make a PDF of my garden plan for May', 'Save this as a PDF: The meeting is on Monday.', 'How do I save this as a PDF?', 'Make it shorter and save it as a PDF', 'Save it'))):
    for q in asks: assert words['saves_earlier'](q) == kind, (q, words['saves_earlier'](q))
# A length that is named counts.
for q, want in (('Make 12 slides about bees', (12, 0)), ('A ten-slide presentation', (10, 0)), ('Make a presentation with 20 content slides', (20, 0)), ('Write a 1,500 word report as a PDF', (0, 1500)), ('A three page Word document', (0, 1200)), ('Make a PDF about my 2 cats', (0, 0))):
    assert words['length'](q) == want, (q, words['length'](q))

# Only a count of the thing being made is its length. What is said about a text that is there already sets none.
for q, want in (('Summarize this 20 page report as a PDF', (0, 0)), ('Turn my 12 page contract into a one page PDF', (0, 400)), ('Make a PDF summary of the first 10 pages', (0, 0)),
                ('Condense these 30 pages into a short Word document', (0, 0)), ('Make a PDF of the 2026 page layout ideas', (0, 0)), ('Make a PDF about 2026 page design trends', (0, 0)),
                ('Summarise this 60 slide deck as a 10 slide PowerPoint', (10, 0)), ('Turn my 50 slides into a 10 slide pptx presentation', (10, 0)), ('Summarise the attached in 10 slides', (10, 0)),
                ('I have a 20 page report, summarise it as a PDF', (0, 0)), ('Here is a 45 slide deck. Make a PDF of it.', (0, 0)), ('Make a PDF summary of a 20 page report', (0, 0)),
                ('Write a summary of a report that is 40 pages long, as a PDF', (0, 0)), ('My report is 20 pages long. Make a PDF summary.', (0, 0)), ('Make a 40 page thesis into slides', (0, 0)),
                ('I need 30 pages checked and returned as a Word document', (0, 0)), ('Give me 10 pages of the contract as a PDF', (0, 0)), ('Make a PDF of 20 pages of notes', (0, 0)),
                ('Make a summary of 20 pages as a PDF', (0, 0)), ('Make one Word document about bees', (0, 0)), ('Shorten my 20 page report to 2 pages and save it as a PDF', (0, 800)),
                ('Make a PowerPoint about bees, 10 slides', (10, 0)), ('Make a PowerPoint about bees (8 slides)', (8, 0)), ('12 slides about bees please, as PowerPoint', (12, 0)),
                ('I want a 10-slide deck about tea', (10, 0)), ('Can you make me a short 3 page summary as a PDF?', (0, 1200)), ('Make the report 5 pages long', (0, 2000)),
                ('Write an essay that is 500 words long as a PDF', (0, 500)), ('Write about 500 words on lighthouses as a PDF', (0, 500)), ('Make a PDF about bees, 500 words.', (0, 500)),
                ('Write an essay of at least 5000 words as a PDF', (0, 5000)), ('Make a presentation with 90 slides', (90, 0))):
    assert words['length'](q) == want, (q, words['length'](q))

# A share for each slide or page is not the length of the whole.
for q, want in (('Make a presentation about bees with 30 words per slide and 5 slides', (5, 0)), ('Make a presentation about bees with 20 words per slide', (0, 0)), ('Make a presentation about bees with 5 slides of 40 words', (5, 0)), ('Make a presentation with 5 slides of about 40 words each', (5, 0)),
                ('Make a presentation with one slide per chapter', (0, 0)), ('Make a PDF with one page per person', (0, 0)), ('Create 5 slides each with a picture', (5, 0)), ('Make a PowerPoint with 5 slides about bees, 30 words per slide', (5, 0)), ('Make a 5 slide presentation about bees with 30 words per slide', (5, 0)), ('Make a presentation with 5 slides and 30 words on each slide', (5, 0))):
    assert words['length'](q) == want, (q, words['length'](q))

# What a copy without the two engines says before any model is loaded.
registry = runpy.run_path('registry.py'); unable = registry['unable']; unable.__globals__['missing'] = {'png', 'mp4'}
for q in ('Write a caption for this image', 'Give me ideas for a short video', 'Can you give me tips for a video job interview?'):
    assert unable(q, []) == '', q
assert 'Making videos' in unable('Make a short video of waves', []) and 'Making pictures' in unable('Draw an illustration of a tree', [])

# The coordinator and the worker themselves, with stand-ins for the model, the files and the memory reading.
STUBS = {
    'resources.py': 'def admit(*a, **k): pass\ndef sample(l): return dict(free_inactive_bytes=2**40)\n',
    'attachments.py': 'def viewer(): return dict(clear=lambda: None)\ndef read_all(*a): return ["Attached notes.", []]\ndef careful(b): return ""\ndef gaps(b): return ""\n',
    'backends.py': 'LONGEST = 32768\ndef chosen(): return dict(runtime="bundled", kind="text")\ndef own(r): return True\ndef loading(e): return "Loading"\ndef tokens(*w): return 10\ndef need(*a): return ("model", 1)\n',
    'budget.py': 'def fitted(talk, limit, *a): return talk(None), limit, 0\n',
    'qwen.py': 'import types\ndef load4(): return type("M", (), {"close": lambda s: None})(), None\ndef predict(m, t, asked, limit, *a): yield types.SimpleNamespace(text="[]" if asked[0]["content"].startswith("Classify") else "ANSWERED", count=1, cut=False, generation_tps=1.0, prompt_tokens=1)\npredict_images = predict\n',
    'mlx/__init__.py': '', 'mlx/core.py': 'def clear_cache(): pass\n', 'bin/sysctl': '#!/bin/sh\necho 1\n'}
source = pathlib.Path.cwd()
with tempfile.TemporaryDirectory() as t:
    d = pathlib.Path(t)
    for f in source.glob('*.py'): shutil.copy(f, d)
    for n, text in STUBS.items(): (d / n).parent.mkdir(exist_ok=True); (d / n).write_text(text)
    (d / 'bin/sysctl').chmod(0o755); (d / 'q4run').write_text('#!/bin/sh\nexec "%s" -B "$@"\n' % sys.executable); (d / 'q4run').chmod(0o755)
    def answer(script, q, past=(), **env):
        r = subprocess.run([sys.executable, '-B', script], input=json.dumps([1, q, list(past)]) + '\n', cwd=d, capture_output=True, text=True, timeout=60,
                           env={**{k: v for k, v in os.environ.items() if not k.startswith('HARBOR')}, 'PATH': str(d / 'bin') + ':/usr/bin:/bin', **env})
        last = json.loads(r.stdout.splitlines()[-1]) if r.stdout else {}
        assert 'answer' in last or 'plan' in last, (q, r.stdout, r.stderr[-800:])
        return last.get('answer', last.get('plan')), r.stdout
    # a file is attached: the question is about it, so nothing is refused unread
    got, out = answer('coordinator.py', 'Create an illustration of what this says', HARBOR_ATTACH='["notes.txt"]')
    assert 'Loading' in out and 'optional engine' in got, out   # not refused before the model: the worker says it
    got, _ = answer('coordinator.py', 'Write a caption for this image')
    assert got == 'ANSWERED', got
    # "longer ... clip" in a chat that never had a video is an ordinary request
    got, _ = answer('worker4.py', 'Write a longer intro for my podcast clip')
    assert got == 'ANSWERED', got
    # the answer before goes into the file word for word, however long it is, and no model rewrites it
    said = '# Bees\n\n' + '\n\n'.join('Paragraph %d says **this** and keeps every word of it.' % n for n in range(1, 25)) + '\n\n- one\n- two'
    for q, kind in (('Save it as a PDF', 'pdf'), ('Save that as a Word file', 'docx'), ('Turn that into a PDF', 'pdf')):
        got, out = answer('worker4.py', q, past=[['Tell me about bees', said, '[]']])
        assert got[0] == [kind] and got[1]['title'] == 'Bees' and got[1]['whole'] and len(got[1]['paragraphs']) == 25 and got[1]['paragraphs'][23] == 'Paragraph 24 says this and keeps every word of it.' and got[1]['paragraphs'][24] == '- one\n- two', got
    # a save that failed is not what the next save is about, and a second save holds the same words as the first
    failed = ['Save that as a PDF', 'Render failed: A PDF made here would show this writing wrongly, so none was made. Ask for a Word document instead.', '[]']
    got, _ = answer('worker4.py', 'Save it as a Word document', past=[['Tell me about bees', said, '[]'], failed, failed])
    assert got[0] == ['docx'] and got[1]['title'] == 'Bees' and len(got[1]['paragraphs']) == 25, got
    code = '# Learning C#\n\nUse `x**2 + y**2` here, **not** `**kwargs`.\n\n```python\n# load data\nz = x**2 + y**2\n```'
    first, _ = answer('worker4.py', 'Save it as a PDF', past=[['How?', code, '[]']])
    assert first[1]['title'] == 'Learning C#' and first[1]['paragraphs'] == ['Use x**2 + y**2 here, not **kwargs.', '# load data\nz = x**2 + y**2'], first
    second, _ = answer('worker4.py', 'Save it as a Word document', past=[['How?', code, '[]'], ['Save it as a PDF', '\n\n'.join([first[1]['title'], *first[1]['paragraphs']]), '["Harbor-9.pdf"]']])
    assert second[0] == ['docx'] and second[1]['paragraphs'] == first[1]['paragraphs'] and second[1]['title'] == first[1]['title'], second
    # a text file is shown cut short below its answer, so its words come from the file; a spreadsheet's answer does not hold its rows, so it is not taken for the whole
    (d / 'artifacts').mkdir(); (d / 'artifacts/Harbor-1.txt').write_text('The first line.\n\n' + 'and more. ' * 500 + '\n\nThe last line.\n')
    got, _ = answer('worker4.py', 'Save it as a PDF', past=[['Make a text file', 'TXT file\n\n```\nThe first line.\n…\n```', '["Harbor-1.txt"]']])
    assert got[1]['paragraphs'][-1] == 'The last line.' and len(got[1]['paragraphs']) == 3, got
    got, _ = answer('worker4.py', 'Save it as a PDF', past=[['Make a spreadsheet', 'Costs\n\nThe costs.', '["Harbor-1.xlsx"]']])
    assert 'Could not validate' in got, got   # it went to the model (whose stand-in writes no plan here)
    # a file that came with the message is not the answer: the answer about it is what gets saved, whatever kind of file it was
    (d / 'artifacts/Harbor-2.txt').write_text('ATTACHED LETTER FROM THE LANDLORD.\n\nSecond paragraph of the attached file.\n')
    for name in ('Harbor-2.txt', 'Harbor-2.md', 'Harbor-2.png', 'Harbor-2.xlsx'):
        got, _ = answer('worker4.py', 'Save that as a PDF', past=[['Summarise this letter\n[Attached: letter]', 'The landlord raises the rent in March.', json.dumps([name])]], HARBOR_ATTACHED_BEFORE=json.dumps([name]))
        assert got[0] == ['pdf'] and got[1]['paragraphs'] == ['The landlord raises the rent in March.'], (name, got)
    got, _ = answer('worker4.py', 'Save that as a PDF', past=[['Summarise this letter', 'The landlord raises the rent in March.', '["Harbor-2.txt"]']])
    assert got[1]['paragraphs'] == ['The landlord raises the rent in March.'], got   # a text file is read only below the answer that lists it
    # a text file made from an attached one: the file that was made is read, not the one that came with the message
    got, _ = answer('worker4.py', 'Save that as a PDF', past=[['Make a text file of it', 'TXT file\n\n```\nThe first line.\n…\n```', '["Harbor-2.txt", "Harbor-1.txt"]']], HARBOR_ATTACHED_BEFORE='["Harbor-2.txt"]')
    assert got[1]['paragraphs'][-1] == 'The last line.' and 'ATTACHED' not in json.dumps(got), got
    # its file is gone: a listing that was cut short is not saved as if it were whole
    got, _ = answer('worker4.py', 'Save that as a PDF', past=[['Make a text file', 'TXT file\n\n```\nThe first line.\n…\n```', '[]']])
    assert 'Could not validate' in got, got
    # a length that is asked for reaches the model, with the room to write it
    (d / 'qwen.py').write_text('import json, types\ndef load4(): return type("M", (), {"close": lambda s: None})(), None\ndef predict(m, t, asked, limit, *a):\n    open("asked.log", "a").write(json.dumps([asked[0]["content"], limit]) + "\\n"); yield types.SimpleNamespace(text=json.dumps(dict(title="T", paragraphs=["p"])), count=1, cut=False, generation_tps=1.0, prompt_tokens=1)\npredict_images = predict\n')
    for q, words_, limit in (('Make a presentation with 30 slides about bees', 'array of exactly 30 brief', 4400), ('Write a 2000 word report about bees as a PDF', 'about 2000 words together', 4800), ('Make a PDF about bees', 'array of 2-5 brief', 2000), ('Make a presentation about bees of 60 words', 'array of 2 plain', 2000)):
        (d / 'asked.log').unlink(missing_ok=True); got, _ = answer('worker4.py', q); system, given = json.loads((d / 'asked.log').read_text().splitlines()[-1])
        assert got[0] in (['pptx'], ['pdf']) and words_ in system and given == limit, (q, given, system[:200])
    got, _ = answer('worker4.py', 'Make 90 slides about bees as a PowerPoint presentation')
    assert 'At most 40 slides' in got, got
    # a request about a long text that is there already is made, not refused (where the words name no format, the stand-in names one)
    (d / 'qwen.py').write_text((d / 'qwen.py').read_text().replace('text=json.dumps(', 'text=\'["pdf"]\' if asked[0]["content"].startswith("Classify") else json.dumps('))
    for q in ('Summarize this 20 page report as a PDF', 'Turn my 12 page contract into a one page PDF', 'Make a PDF summary of the first 10 pages', 'Condense these 30 pages into a short Word document',
              'Make a PDF of the 2026 page layout ideas', 'Make a 10 slide PowerPoint presentation from this 60 slide deck', 'Turn my 50 slides into a 10 slide pptx presentation', 'Make a PowerPoint from this 60 slide deck'):
        got, _ = answer('worker4.py', q)
        assert type(got) is list and got[0] in (['pptx'], ['pdf'], ['docx']), (q, got)
    # the same wishes in other languages: the model is asked whether a file is wanted, and an answer is saved as it stands
    for q in ('Erstelle mir eine PowerPoint Präsentation', 'Erstelle eine Excel-Datei', 'Crée un tableur sur les abeilles', 'Hazme una hoja de cálculo', 'एक फ़ाइल बनाओ', 'エクセルで表を作って'):
        got, _ = answer('worker4.py', q); assert type(got) is list and got[0] == ['pdf'], (q, got)
    said_ = [['Bienen?', 'Bienen machen Honig.', '[]']]
    for q, kind_ in (('Speichere das als PDF', 'pdf'), ('Speichere das bitte als Word-Datei ab.', 'docx'), ('Enregistre ça en PDF', 'pdf'), ('Guárdalo como PDF', 'pdf'), ('Сохрани это как PDF', 'pdf'), ('把它保存为PDF', 'pdf'), ('これをPDFとして保存してください', 'pdf')):
        got, _ = answer('worker4.py', q, past=said_); assert got[0] == [kind_] and got[1]['paragraphs'] == ['Bienen machen Honig.'], (q, got)
    own_ = types.SimpleNamespace(**runpy.run_path(str(d / 'resolve.py')))
    for q in ('Wie heißt du?', 'What does this word mean?', 'How do I sum a column in Excel?', 'Bonjour, ça va ?'): assert not own_.elsewhere(q), q
    for q in ('Speichere das Rezept für Kuchen als PDF und ein Bild', 'Exporte en PDF un poème sur la mer'): assert not own_.saves_earlier(q), q
    got, _ = answer('worker4.py', 'Make the video longer', past=[['Make a video', 'A sea.', '["Harbor-1.mp4"]']])
    assert got[0] == ['mp4'] and got[1]['_video'] == 'Harbor-1.mp4', got   # an earlier video is still revised
print('PASS only the thing being made counts as a file request')

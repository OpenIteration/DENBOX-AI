"""Pages that give two values for one thing (PLANTED) and pages with two values that are both right (FINE), for the look for contradictions in work.py. The pages and names are
made up. (kind, title, passages, the answer of a task).
    build/runtime/bin/python3 -I tests/contradictions.py [MODEL FOLDER [ANOTHER work.py TO COMPARE WITH]]
Without a model: how many of each the program would put to the model at all. With one: what the owner would read."""
import pathlib, runpy, sys, tempfile, types

PLANTED = [
    ('table and text', 'Smoky tea', ['Price | €27.00', 'Weight | 100 g', 'The smoky tea costs €31.00 and comes in a tin.'], 'It costs €27.00.'),
    ('table and text', 'Smoky tea', ['Price | €27.00', 'Weight | 100 g', 'The smoky tea costs €31.00 and comes in a tin.'], 'It costs €31.00.'),
    ('table and text', 'Our teas', ['Smoky tea | 100 g | €27.00 | in stock', 'Mint tea | 100 g | €9.00 | in stock', 'Get our smoky tea for just €31.00.'], 'The smoky tea is €27.00.'),
    ('table and text', 'Kiln hire', ['Small kiln | 2 days | 80 euros', 'Large kiln | 2 days | 140 euros', 'You pay 95 euros for the small kiln.'], 'The small kiln is 80 euros.'),
    ('table and text', 'Room 4', ['Beds | 2', 'Price per night | 88 euros', 'Room 4 costs 96 euros per night, breakfast included.'], 'Room 4 is 88 euros a night.'),
    ('two sentences', 'Harbour ferry', ['The crossing takes 25 minutes.', 'Bicycles are free.', 'Crossing time: 40 minutes.'], 'The crossing takes 25 minutes.'),
    ('two sentences', 'Town pool', ['The pool opens at 9:00.', 'Lockers need a coin.', 'We open the pool at 10:00.'], 'It opens at 9:00.'),
    ('two sentences', 'Delivery', ['Delivery costs 4.90 euros.', 'We pack in paper.', 'Delivery: 3.50 euros.'], 'Delivery is 4.90 euros.'),
    ('two sentences', 'Evening course', ['The course starts on 12 January 2027.', 'Bring a pencil.', 'Start of the course: 19 January 2027.'], 'It starts on 12 January 2027.'),
    ('two sentences', 'Grant', ['Applications close on 1 March 2027.', 'One page is enough.', 'The closing date for applications is 15 March 2027.'], 'The last day is 1 March 2027.'),
    ('two sentences', 'Shelf Nord', ['The shelf is 80 cm wide.', 'It comes in oak.', 'Width of the shelf: 90 cm.'], 'It is 80 cm wide.'),
    ('two sentences', 'Bread', ['Each loaf weighs 750 g.', 'Baked daily.', 'Weight per loaf: 500 g.'], 'A loaf weighs 750 g.'),
    ('two sentences', 'Loan', ['The interest rate is 3.9 %.', 'Fixed for the whole term.', 'Interest rate: 4.4 %.'], 'The rate is 3.9 %.'),
    ('two sentences', 'Lieferung', ['Die Lieferung kostet 4,90 €.', 'Wir packen in Papier.', 'Lieferkosten: 6,50 €.'], 'Die Lieferung kostet 4,90 €.'),
    ('singular and plural', 'Zoo', ['Tickets cost €14.', 'Dogs stay outside.', 'A ticket is €16.'], 'A ticket costs €14.'),
    ('word order', 'Workshop', ['The deposit for the workshop is 50 euros.', 'Bring gloves.', 'WORKSHOP DEPOSIT: 75 EUROS'], 'The deposit is 50 euros.'),
    ('other words', 'Cable car', ['The ride takes 12 minutes.', 'Dress warmly.', 'The trip lasts 99 minutes.'], 'It takes 12 minutes.'),
    ('other words', 'Museum', ['Admission is €8.', 'Bags go in the lockers.', 'You pay €11 to get in.'], 'Admission is €8.'),
    ('other words', 'Phone', ['The battery lasts 20 hours.', 'It has a bright screen.', 'Endurance: 14 hours.'], 'The battery lasts 20 hours.'),
    ('speaks of itself', 'Lake boat', ['A round trip takes 45 minutes.', 'The time given above is out of date and wrong, it is 70 minutes.'], 'It takes 45 minutes.')]
FINE = [
    ('other thing', 'Cupboard', ['Width: 60 cm', 'Height: 180 cm', 'Depth: 40 cm'], 'It is 60 cm wide.'),
    ('other thing', 'Fees of the town', ['Garden waste card: 30 euros a year', 'Fishing licence: 45 euros a year', 'Market stall: 12 euros a day'], 'The garden waste card is 30 euros.'),
    ('other thing', 'Our teas', ['Smoky tea | 100 g | €27.00', 'Mint tea | 100 g | €9.00', 'Rose tea | 50 g | €11.00'], 'The smoky tea is €27.00.'),
    ('other thing', 'Internet', ['Set-up: 39 euros, once', 'Monthly price: 24.99 euros', 'Router: 4 euros a month'], 'It is 24.99 euros a month.'),
    ('other thing', 'Tea chest', ['Price: €27.00', 'Delivery costs €4.50.'], 'It costs €27.00.'),
    ('other thing', 'Course', ['The course starts on 12 January 2027.', 'The course ends on 9 March 2027.'], 'It starts on 12 January 2027.'),
    ('other thing', 'Library', ['The library opens at 9:00.', 'The library closes at 18:00.'], 'It opens at 9:00.'),
    ('other people', 'Museum', ['Admission for adults: €12', 'Admission for children: €5', 'Admission for students: €8'], 'Adults pay €12.'),
    ('other people', 'Parking', ['Parking permit for residents: 30 euros', 'Parking permit for visitors: 55 euros'], 'Residents pay 30 euros.'),
    ('other day', 'Town pool', ['The pool opens at 9:00 from Monday to Friday.', 'The pool opens at 11:00 on Sunday.'], 'It opens at 9:00 on weekdays.'),
    ('other day', 'Opening hours', ['Monday | 09:00 | 17:00', 'Saturday | 10:00 | 14:00'], 'On Monday it opens at 09:00.'),
    ('other size', 'Pizza', ['Small pizza: €9', 'Large pizza: €14'], 'The small pizza is €9.'),
    ('other size', 'Parcel', ['A parcel up to 2 kg costs €5.', 'A parcel up to 10 kg costs €9.'], 'It costs €5.'),
    ('other time', 'Membership', ['Until December 2026 membership costs 20 euros.', 'From January 2027 membership costs 24 euros.'], 'It costs 24 euros.'),
    ('other time', 'Bakery', ['Last year a loaf cost €3.20.', 'A loaf costs €3.60.'], 'A loaf costs €3.60.'),
    ('written another way', 'Delivery', ['Delivery costs 4.90 euros.', 'Lieferung: 4,90 €', 'Delivery: €4.90'], 'Delivery is 4.90 euros.'),
    ('written another way', 'Ferry', ['The crossing takes 90 minutes.', 'Crossing: 1.5 hours'], 'It takes 90 minutes.'),
    ('written another way', 'Shelf', ['The shelf is 80 cm wide.', 'Width of the shelf: 0.8 m'], 'It is 80 cm wide.'),
    ('condition', 'Shop', ['Delivery costs 4.90 euros.', 'Delivery is free from 40 euros.'], 'Delivery is 4.90 euros.'),
    ('condition', 'Kiln hire', ['The kiln costs 80 euros a day.', 'The kiln costs 400 euros a week.'], 'It is 80 euros a day.')]


# written only after the rule was finished on the two lists above. Counted for the first time 7 of 10 planted ones and 2 of 10 fine ones got through; then “a day pass”, “one lesson”, years and
# plain numbers were corrected, so this list is not new any more either
PLANTED2 = [
    ('table and text', 'Oak bench', ['Price | 189 euros', 'Material | oak', 'Our oak bench now costs only 209 euros.'], 'The bench costs 189 euros.'),
    ('table and text', 'Hall for hire', ['Hall A | 60 seats | 120 euros', 'Hall B | 90 seats | 180 euros', 'The hire of Hall A is 150 euros.'], 'Hall A costs 120 euros.'),
    ('table and text', 'Bike lock', ['Weight | 1.2 kg', 'Colour | black', 'The lock weighs 1.8 kg.'], 'It weighs 1.2 kg.'),
    ('two sentences', 'Night bus', ['The night bus leaves at 23:40.', 'Dogs travel free.', 'Departure of the night bus: 23:55.'], 'It leaves at 23:40.'),
    ('two sentences', 'Repair shop', ['Repairs take 5 days.', 'Ring the bell.', 'Time for a repair: 8 days.'], 'It takes 5 days.'),
    ('two sentences', 'Choir', ['The concert is on 5 June 2027.', 'Tea is served.', 'Concert date: 6 June 2027.'], 'It is on 5 June 2027.'),
    ('two sentences', 'Miete', ['Die Miete beträgt 640 Euro.', 'Der Keller ist trocken.', 'Miete: 690 €'], 'Die Miete ist 640 Euro.'),
    ('two sentences', 'Tent', ['The tent holds 3 people and is 210 cm long.', 'Green or grey.', 'Length of the tent: 230 cm.'], 'It is 210 cm long.'),
    ('singular and plural', 'Pottery class', ['Lessons cost 18 euros.', 'Clay is there.', 'One lesson: 22 euros.'], 'A lesson is 18 euros.'),
    ('table and text', 'Pass', ['Day pass | €9', 'Week pass | €30', 'A day pass costs €11.'], 'The day pass is €9.')]
FINE2 = [
    ('other thing', 'Table Lund', ['Length: 140 cm', 'Width: 70 cm', 'Height: 75 cm'], 'It is 140 cm long.'),
    ('other thing', 'Boat hire', ['Rowing boat: 12 euros an hour', 'Pedal boat: 16 euros an hour'], 'A rowing boat is 12 euros.'),
    ('other thing', 'Phone plan', ['Price: 9.99 euros a month', 'SIM card: 10 euros, once'], 'It is 9.99 euros a month.'),
    ('other thing', 'Night bus', ['The bus leaves Dorn at 23:40.', 'The bus reaches Velm at 00:15.'], 'It leaves at 23:40.'),
    ('other people', 'Zoo', ['Adults | €14', 'Children | €7'], 'Adults pay €14.'),
    ('other day', 'Baker', ['Open on Saturday from 7:00', 'Open on Sunday from 8:00'], 'On Saturday from 7:00.'),
    ('other time', 'Rent', ['In 2025 the rent was 600 euros.', 'In 2026 the rent is 640 euros.'], 'The rent is 640 euros.'),
    ('written another way', 'Rope', ['The rope is 2.5 m long.', 'Length: 250 cm'], 'It is 2.5 m long.'),
    ('condition', 'Print shop', ['10 cards cost 4 euros.', '50 cards cost 15 euros.'], '10 cards are 4 euros.'),
    ('condition', 'Car park', ['The first hour costs 2 euros.', 'Every further hour costs 1.50 euros.'], 'The first hour costs 2 euros.')]


def look(work, case, aside):
    kind, title, lines, answer = case; o = types.SimpleNamespace(st=dict(doubt=None, said=[], results=[], texts=[dict(name='the page “%s” (https://made-up.example/)' % title, text='\n'.join(lines))], task='%s: what does the page say?' % title), aside=aside)
    if hasattr(work['Work'], 'pressed'): o.pressed = types.MethodType(work['Work'].pressed, o)   # not in the versions before 24 December
    return work['Work'].against(o, answer)


def count(work, make):
    """{'PLANTED'/'FINE': {kind: [noticed, all]}} and the names of what was missed or falsely noticed."""
    out, odd = {}, []
    for name, cases in (('PLANTED', PLANTED), ('FINE', FINE), ('PLANTED2', PLANTED2), ('FINE2', FINE2)):
        c = out[name] = {}
        for case in cases:
            asked = []; said = look(work, case, make(asked)); hit = bool(said or asked and asked[0] == 'asked'); n = c.setdefault(case[0], [0, 0]); n[0] += hit; n[1] += 1
            if hit != name.startswith('PLANTED'): odd.append((name, case[0], case[1], case[3], said.replace('\n', ' ')[:260]))
    return out, odd


def show(title, v):
    print(title)
    for name, c in v[0].items(): print('  %-8s %2d of %2d' % (name, sum(n for n, _ in c.values()), sum(a for _, a in c.values())), ' '.join('%s %d/%d' % (k, *n) for k, n in c.items()))
    for o in v[1]: print('    ', o)


if __name__ == '__main__':
    HERE = pathlib.Path(__file__).resolve().parents[1]; model, others = sys.argv[1:2], sys.argv[2:]
    works = [(str(f), runpy.run_path(str(f))) for f in [HERE / 'work.py', *others]]
    for f, w in works: show(f + '\nput to the model or noticed by the program', count(w, lambda asked: lambda q, limit=0: asked.append('asked') or {}))
    if model:
        sys.argv = sys.argv[:2]; home = runpy.run_path(str(HERE / 'tests/work_real.py'))['home']
        with tempfile.TemporaryDirectory() as t:
            m = works[0][1]['Model'](cwd=str(home(pathlib.Path(t).resolve(), model[0])))
            try:
                for f, w in works:
                    me = types.SimpleNamespace(model=m, pause=lambda: None, spend=lambda v, b: None); show(f + '\nwhat the owner would read, with the model', count(w, lambda asked: lambda q, limit=0: w['Work'].aside(me, q, limit)))
            finally: m.close()

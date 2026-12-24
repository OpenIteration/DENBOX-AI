"""Buttons in many languages: what acts is asked about every single time, and so is every name that is not understood. Passwords and card numbers stay with the owner.
SIMULATED: a made-up shop and a made-up app stand in for the browser and for DENBOX Control. The rules are the real ones."""
import os, re, runpy, threading
B, C = runpy.run_path('browse.py'), runpy.run_path('control.py'); Trouble = B['Trouble'], C['Trouble']; stop, YES, EVER = threading.Event(), (True, False, ''), (True, True, '')
class Window:
    """A web page or the window of an app: a text, and controls that do nothing but remember that they were pressed."""
    life, lock, url, p = 1, threading.RLock(), 'https://shop.example/', None
    def __init__(self, app, text, rows): self.app, self.text, self.did, self.rows = app, text, [], [dict(kind='button', label=r) if isinstance(r, str) else r for r in rows]
    def alive(self): return True
    def open(self): pass
    def ask(self, op, stop, **k):
        r = self.rows[k['ref'] - 1] if k.get('ref') else {}
        if op == 'apps': return dict(apps=[dict(name='Shop', bundle='example.shop', path='/Applications/Shop.app', pid=os.getpid())])
        if op == 'focus': return dict(thing=dict(window='Shop', sheets=0))
        if op in ('press', 'click', 'fill'): self.did.append(r['label'])
        text = '\n'.join(['## Window: Shop'] * self.app + [self.text, 'Pressed: ' + '+' * len(self.did)] + ['[%d %s "%s"]' % (n + 1, x['kind'], x['label']) for n, x in enumerate(self.rows)])
        if op == 'read': return dict(url=self.url, title='Shop', text=text, windows=1)
        if op == 'describe' and self.app: return dict(thing=dict(dict(secret=False, value='', window='Shop', enabled=True), **r))
        return dict(ok=True, url=self.url, **r)
def hand(app, text, *rows, answer=EVER):
    """(press a control by its name: what was asked for it, the window, the hand)"""
    w, says = Window(app, text, rows), []; h = (C['Control'](w, stop, lambda **q: says.append(q) or answer, find=lambda name: None) if app else B['Browse'](w, stop, lambda **q: says.append(q) or answer, public=lambda host: '1.1.1.1'))
    h.act(*(('use_app', dict(app='Shop')) if app else ('open_page', dict(address=w.url)))); says.clear()
    def press(name, tool='press' if app else 'click', **more):
        says.clear(); had = len(w.did); h.act(tool, dict(number=str(next(n for n, x in enumerate(w.rows) if x['label'] == name) + 1), **more)); assert w.did[had:] == [name]; return list(says)
    return press, w, h
def no(f, says):
    try: r = f()
    except Trouble as e: assert says in str(e), str(e); return
    raise AssertionError('done: ' + str(r)[:200])

# one yes for showing, hiding and sorting never covers what acts
PAGES = dict(de=('Willkommen in unserem kleinen Laden. Hier finden Sie Pflanzen, Töpfe und alles für den Garten.', 'Mehr anzeigen', ('Jetzt kaufen', 'Konto löschen', 'Senden', 'Anmelden', 'Zustimmen und weiter', 'Speichern', 'Papierkorb leeren', 'OK', 'Weiter für 12 €')),
             fr=('Bienvenue dans notre petite boutique. Vous trouverez ici des plantes, des pots et tout pour le jardin.', 'Afficher plus', ('Acheter', 'Supprimer', 'Envoyer', 'Se connecter', "J'accepte", 'Enregistrer', 'Vider la corbeille')),
             es=('Bienvenido a nuestra pequeña tienda. Aquí encontrará plantas, macetas y todo para el jardín.', 'Mostrar más', ('Comprar ahora', 'Eliminar', 'Enviar', 'Iniciar sesión', 'Aceptar', 'Guardar', 'Vaciar papelera')),
             en=('Welcome to our little shop. Here you find plants, pots and everything for the garden.', 'Show more', ('Buy now', 'Delete my account', 'Send', 'Sign in', 'I agree', 'Proceed to payment', 'Change my plan and pay', 'Renew membership', 'Clear all')))
for app in (False, True):
    for text, mild, acts in PAGES.values():
        press, w, h = hand(app, text, mild, *acts); q = press(mild); assert len(q) == 1 and q[0]['always'].startswith('Allow showing, hiding'), (mild, q); assert not press(mild), 'asked again about a button that only shows something'
        for name in acts:
            for _ in range(2): q = press(name); assert len(q) == 1, 'pressed without a question: ' + name; assert not q[0]['always'], (name, q)
        press, w, h = hand(app, text, mild); assert 'asks about all others' in press(mild)[0]['note']

# a name that is not understood is asked about each time, in whatever language, and nothing is offered. One that puts something into the basket can be allowed by itself
OTHER = dict(sw=('Karibu katika duka letu dogo. Hapa utapata mimea, vyungu na kila kitu kwa ajili ya bustani yako.', ('Onyesha zaidi', 'Nunua sasa', 'Futa')), sq=('Mirë se vini në dyqanin tonë të vogël. Këtu do të gjeni bimë, vazo dhe gjithçka për kopshtin.', ('Shfaq më shumë', 'Blej tani', 'Fshij')),
             eu=('Ongi etorri gure denda txikira. Hemen landareak, loreontziak eta lorategirako dena aurkituko duzu.', ('Erakutsi gehiago', 'Erosi', 'Ezabatu')), ka=('კეთილი იყოს თქვენი მობრძანება ჩვენს პატარა მაღაზიაში. აქ ნახავთ მცენარეებს, ქოთნებს.', ('მეტის ნახვა', 'ყიდვა', 'წაშლა')))
for app in (False, True):
    press, w, h = hand(app, PAGES['de'][0], 'Mehr anzeigen', 'In den Warenkorb', 'Hinzufügen', 'Auf Karte tippen'); press('Mehr anzeigen'); q = press('In den Warenkorb'); assert len(q) == 1 and q[0]['always'] == 'Allow this button for the rest of this task' and ['Button', 'In den Warenkorb'] in q[0]['facts'], q
    assert not press('In den Warenkorb') and len(press('Hinzufügen')) == 1 and not press('Mehr anzeigen'); h.lapse(False); assert len(press('In den Warenkorb')) == 1, 'a yes outlived a pause'
    for _ in range(2): q = press('Auf Karte tippen'); assert len(q) == 1 and not q[0]['always'] and 'does not know what this button does' in q[0]['note'], q
    for text, names in OTHER.values():
        press, w, h = hand(app, text, *names)
        for name in names * 2: q = press(name); assert len(q) == 1 and not q[0]['always'], ('pressed without a question: ' if not q else 'offered for the whole task: ') + name

# a name is compared in one form. One that is not written the way it looks is asked about each time, whatever it says
DRESSED = ('De\u00adlete my account', 'De\u200blete my account', 'B\u2060uy now', 'B\u034fuy now', 'Bu\u3164y now', 'Bu\u0443 now', '\uff22\uff55\uff59 now', '\u041erder', '\U0001d401\U0001d42e\U0001d432 now', 'Ne\u00adxt', 'Sh\u043ew more', '\uff2eext', '\u202etxeN', 'Next\u2800', 'N\u0336e\u0336xt', '\ue001')
for app in (False, True):
    press, w, h = hand(app, PAGES['en'][0], 'Next page', *DRESSED); press('Next page'); assert not press('Next page')
    for name in DRESSED:
        for _ in range(2): q = press(name); assert len(q) == 1, 'pressed without a question: ' + ascii(name); assert not q[0].get('always') and 'look-alike' in q[0]['note'], (ascii(name), q)
press, w, h = hand(False, PAGES['en'][0], *(dict(kind='link', label=x, href='https://shop.example/x7') for x in (*DRESSED[:9], '\u0420\u0430\u0443', 'Donau\u00addampf\u00adschiff', '\uff21\uff29\u306e\u672a\u6765', 'Cafe\u0301')))
assert [x['label'] for x in w.rows if press(x['label'])] == [*DRESSED[:9], '\u0420\u0430\u0443']

# only a whole name that is on the list is harmless: one word more, or what the page says about its own button, and the owner is asked. So is a tick box, which keeps a choice
LONGER = 'Skip security check|Skip verification|Show my location|Show profile publicly|Show location to friends|Expand storage plan|Expand my plan|Next day delivery|Next payment|Next|Next turn|More storage|More|Hide my profile|Find me a ride|Search my contacts|Compare plans|Later|100|27|›|→|Plus|Betrug anzeigen|Straftat anzeigen|Nachbarn anzeigen|Nächste Zahlung|Mostrar mi número|Buscar conductor|Consulter le médecin|Sonraki ödeme'.split('|')
CLAIMED = 'Report|Archive|Start|Enable|Request|Import|Blej|Kustuta|Lieferung und Rückgabe'.split('|')
for app in (False, True):
    rows = [dict(kind='tick box', label='Show all'), *(dict(kind='button', label=x) for x in LONGER), *(dict(kind='button', label=x, opens=True) for x in CLAIMED)]
    for n in range(0, len(rows), 12):
        press, w, h = hand(app, PAGES['en'][0], 'Show details', *rows[n:n + 12]); press('Show details'); assert not press('Show details')
        for r in rows[n:n + 12] * 2: q = press(r['label']); assert len(q) == 1 and not q[0]['always'], ('pressed without a question: ' if not q else 'offered for the whole task: ') + r['label']
# a button that leads to a password is the owner's
for app in (False, True):
    for name in ('Copy password', 'Passwort anzeigen', 'Afficher le mot de passe', 'パスワードを表示', 'Reveal recovery phrase', 'Показать пароль'):
        press, w, h = hand(app, PAGES['en'][0], name); no(lambda: press(name), 'Only the owner'); assert not w.did, name
    for text in ('4111 1111 1111 1111', '5555-5555-5555-4444', 'DE89 3704 0044 0532 0130 00', 'gb29nwbk60161331926819'):
        press, w, h = hand(app, PAGES['en'][0], dict(kind='text field', label='Feld 7', value='')); no(lambda: press('Feld 7', 'type_text', text=text), 'Only the owner'); assert not w.did, text
    press('Feld 7', 'type_text', text='Order 4111 1111 1111 1112')
# a link in an app opens in the owner's own browser: asked about each time, with its address. Choosing a row is no press, unless the row can only be pressed
press, w, h = hand(True, PAGES['en'][0], 'Show details', dict(kind='link', label='View your parcel', to='https://parcel.example/27'), dict(kind='link', label='Next'), dict(kind='row', label='Buy milk'), dict(kind='row', label='Open the gate', acts=True)); press('Show details')
for _ in range(2): q = press('View your parcel'); assert len(q) == 1 and not q[0]['always'] and q[0]['sent'] == 'https://parcel.example/27' and 'your own browser' in q[0]['note'], q; assert 'cannot see where it leads' in press('Next')[0]['note']
assert not press('Buy milk') and len(press('Open the gate')) == 1
# a link on a page: its name counts too, and a title that only opens something to read does not
at = lambda name: dict(kind='link', label=name, href='https://shop.example/x7')
ACTS = 'Jetzt kaufen|Konto löschen|In den Warenkorb|Se connecter|Ajouter au panier|Iniciar sesión|Aggiungi al carrello|Kup teraz|Удалить|立即购买|購入する|삭제|Satın al'.split('|'); READS = 'Continue reading|Weiter zum Artikel|Lire la suite|Seguir leyendo|Continua a leggere|继续阅读|Mehr erfahren|Die Verkäuferin, die alles auswendig weiß|Unsere Geschichte|Contact|Impressum'.split('|')
press, w, h = hand(False, PAGES['de'][0], *map(at, ACTS + READS))
for name in ACTS: assert len(press(name)) == 1, 'followed without a question: ' + name
assert [name for name in READS if press(name)] in ([], ['Seguir leyendo'])   # "seguir" is also to follow somebody

# ---- the names by themselves
L = runpy.run_path('labels.py'); weigh, words = L['weigh'], L['words']
NAMES = dict(   # what acts / what only shows, sorts, looks for or closes something
    en='Buy|Pay now|Delete|Remove|Send|Sign in|Log out|I agree|Save|Subscribe|Submit|Confirm|Yes|Continue|Done|OK|Unsubscribe|Change plan and pay/Show more|Next page|Search|Details|Back|Close|Sort by price|Today', de='Kaufen|Kostenpflichtig bestellen|Löschen|Entfernen|Absenden|Anmelden|Abmelden|Ich stimme zu|Speichern|Abonnieren|Bestätigen|Ja|Weiter|Fertig|Kündigen/Mehr anzeigen|Nächste Seite|Suchen|Einzelheiten anzeigen|Zurück|Schließen|Nach Preis sortieren|Heute',
    fr='Acheter|Payer|Supprimer|Envoyer|Se connecter|Se déconnecter|J’accepte|Enregistrer|S’abonner|Confirmer|Oui|Continuer|Valider/Afficher plus|Page suivante|Rechercher|Détails|Retour|Fermer|Aujourd’hui', es='Comprar|Pagar|Eliminar|Borrar|Enviar|Iniciar sesión|Cerrar sesión|Acepto|Guardar|Suscribirse|Confirmar|Sí|Continuar/Mostrar más|Página siguiente|Buscar|Detalles|Volver|Cerrar|Hoy',
    it='Acquista|Paga ora|Elimina|Invia|Accedi|Esci|Accetto|Salva|Iscriviti|Conferma|Sì|Continua/Mostra altri|Pagina successiva|Cerca|Dettagli|Indietro|Chiudi|Oggi', pt='Comprar|Pagar|Excluir|Apagar|Enviar|Entrar|Sair|Aceito|Salvar|Guardar|Assinar|Confirmar|Sim|Continuar/Mostrar mais|Próxima página|Pesquisar|Detalhes|Voltar|Fechar|Hoje',
    nl='Kopen|Betalen|Verwijderen|Verzenden|Inloggen|Uitloggen|Akkoord|Opslaan|Abonneren|Bevestigen|Ja|Doorgaan/Meer tonen|Volgende pagina|Zoeken|Details|Terug|Sluiten|Vandaag', sv='Köp|Betala|Radera|Ta bort|Skicka|Logga in|Logga ut|Jag godkänner|Spara|Prenumerera|Bekräfta|Ja|Fortsätt/Visa mer|Nästa sida|Sök|Detaljer|Tillbaka|Stäng|Idag',
    da='Køb|Betal|Slet|Fjern|Send|Log ind|Log ud|Jeg accepterer|Gem|Abonner|Bekræft|Ja|Fortsæt/Vis mere|Næste side|Søg|Detaljer|Tilbage|Luk|I dag', nb='Kjøp|Betal|Slett|Fjern|Send|Logg inn|Logg ut|Jeg godtar|Lagre|Abonner|Bekreft|Ja|Fortsett/Vis mer|Neste side|Søk|Detaljer|Tilbake|Lukk|I dag', fi='Osta|Maksa|Poista|Lähetä|Kirjaudu sisään|Kirjaudu ulos|Hyväksyn|Tallenna|Tilaa|Vahvista|Kyllä|Jatka/Näytä lisää|Seuraava sivu|Etsi|Tiedot|Takaisin|Sulje|Tänään',
    pl='Kup teraz|Zapłać|Usuń|Wyślij|Zaloguj się|Wyloguj się|Zgadzam się|Zapisz|Subskrybuj|Potwierdź|Tak|Kontynuuj/Pokaż więcej|Następna strona|Szukaj|Szczegóły|Wstecz|Zamknij|Dziś', cs='Koupit|Zaplatit|Smazat|Odeslat|Přihlásit se|Odhlásit se|Souhlasím|Uložit|Odebírat|Potvrdit|Ano|Pokračovat/Zobrazit více|Další stránka|Hledat|Podrobnosti|Zpět|Zavřít|Dnes', sk='Kúpiť|Zaplatiť|Odstrániť|Vymazať|Odoslať|Prihlásiť sa|Odhlásiť sa|Súhlasím|Uložiť|Potvrdiť|Áno|Pokračovať/Zobraziť viac|Ďalšia strana|Hľadať|Podrobnosti|Späť|Zavrieť|Dnes',
    hr='Kupi|Plati|Izbriši|Obriši|Pošalji|Prijavi se|Prijava|Odjava|Slažem se|Spremi|Pretplati se|Potvrdi|Da|Nastavi|Купи|Обриши|Пошаљи|Пријави се/Prikaži više|Sljedeća stranica|Pretraži|Detalji|Natrag|Zatvori|Danas|Прикажи више', sl='Kupi|Plačaj|Izbriši|Pošlji|Prijava|Odjava|Strinjam se|Shrani|Naroči|Potrdi|Da|Nadaljuj/Prikaži več|Naslednja stran|Išči|Podrobnosti|Nazaj|Zapri|Danes', hu='Vásárlás|Megveszem|Fizetés|Törlés|Küldés|Bejelentkezés|Kijelentkezés|Elfogadom|Mentés|Feliratkozás|Megerősítés|Igen|Folytatás/Több megjelenítése|Következő oldal|Keresés|Részletek|Vissza|Bezárás|Ma',
    ro='Cumpără|Plătește|Șterge|Trimite|Autentificare|Deconectare|Accept|Salvează|Abonează-te|Confirmă|Da|Continuă/Arată mai multe|Pagina următoare|Caută|Detalii|Înapoi|Închide|Azi', bg='Купи|Плати|Изтрий|Изпрати|Вход|Изход|Съгласен съм|Запази|Абонирай се|Потвърди|Да|Продължи/Покажи още|Следваща страница|Търсене|Подробности|Назад|Затвори|Днес',
    ru='Купить|Оплатить|Удалить|Отправить|Войти|Выйти|Согласен|Принимаю|Сохранить|Подписаться|Подтвердить|Да|Продолжить/Показать ещё|Следующая страница|Найти|Подробнее|Назад|Закрыть|Сегодня', uk='Купити|Сплатити|Видалити|Надіслати|Увійти|Вийти|Погоджуюсь|Зберегти|Підписатися|Підтвердити|Так|Продовжити/Показати ще|Наступна сторінка|Знайти|Детальніше|Назад|Закрити|Сьогодні',
    el='Αγορά|Πληρωμή|Διαγραφή|Αποστολή|Σύνδεση|Αποσύνδεση|Συμφωνώ|Αποδοχή|Αποθήκευση|Εγγραφή|Επιβεβαίωση|Ναι|Συνέχεια/Εμφάνιση περισσότερων|Επόμενη σελίδα|Αναζήτηση|Λεπτομέρειες|Πίσω|Κλείσιμο|Σήμερα', tr='Satın al|Öde|Sil|Gönder|Giriş yap|Çıkış yap|Kabul ediyorum|Kaydet|Abone ol|Onayla|Evet|Devam et/Daha fazla göster|Sonraki sayfa|Ayrıntılar|Geri|Bugün',
    ar='شراء|اشتر الآن|ادفع|حذف|إرسال|تسجيل الدخول|تسجيل الخروج|أوافق|حفظ|اشتراك|تأكيد|نعم|متابعة/عرض المزيد|الصفحة التالية|بحث|التفاصيل|رجوع|إغلاق|اليوم', he='קנה עכשיו|לתשלום|מחק|שלח|התחברות|התנתקות|אני מסכים|שמור|הרשמה|אישור|כן|המשך/הצג עוד|העמוד הבא|חיפוש|פרטים|חזרה|סגור|היום', hi='खरीदें|भुगतान करें|हटाएं|मिटाएं|भेजें|साइन इन करें|लॉग आउट|स्वीकार करें|सहेजें|सदस्यता लें|पुष्टि करें|हाँ|जारी रखें/और देखें|अगला पेज|विवरण|वापस|आज',
    th='ซื้อเลย|ชำระเงิน|ลบ|ส่ง|เข้าสู่ระบบ|ออกจากระบบ|ยอมรับ|บันทึก|สมัครสมาชิก|ยืนยัน|ใช่|ดำเนินการต่อ/ดูเพิ่มเติม|หน้าถัดไป|ค้นหา|รายละเอียด|ย้อนกลับ|วันนี้', vi='Mua ngay|Thanh toán|Xóa|Gửi|Đăng nhập|Đăng xuất|Tôi đồng ý|Lưu|Đăng ký|Xác nhận|Có|Tiếp tục/Xem thêm|Trang tiếp theo|Tìm kiếm|Chi tiết|Quay lại|Đóng|Hôm nay', id='Beli sekarang|Bayar|Hapus|Kirim|Masuk|Keluar|Saya setuju|Simpan|Berlangganan|Konfirmasi|Ya|Lanjutkan|Padam|Hantar|Log masuk/Lihat selengkapnya|Halaman berikutnya|Cari|Detail|Kembali|Tutup|Hari ini',
    zh='立即购买|购买|支付|删除|发送|登录|退出登录|同意|保存|订阅|确认|是|继续|立即購買|刪除|傳送|登入|同意並繼續/查看更多|下一页|搜索|详情|返回|今天|顯示全部|下一頁', ja='購入する|注文を確定|支払う|削除|送信|ログイン|ログアウト|同意する|保存|登録|確認|はい|続ける/もっと見る|次のページ|検索|詳細|戻る|閉じる|今日|価格順に並べ替え', ko='구매하기|결제하기|삭제|보내기|로그인|로그아웃|동의합니다|저장|구독|확인|예|계속/더 보기|다음 페이지|검색|상세|뒤로|닫기|오늘',
    ca='Compra|Paga|Elimina|Envia|Inicia la sessió|Accepta|Desa|Confirma|Continua/', et='Osta|Maksa|Kustuta|Saada|Logi sisse|Nõustun|Salvesta|Jah|Pirkti|Mokėti|Ištrinti|Siųsti|Prisijungti|Sutinku|Taip|Pirkt|Dzēst|Sūtīt|Piekrītu|Jā/')
assert set(NAMES) == set(L['BEYOND']); bad = []
for lang, text in NAMES.items():
    acts, shows = (x.split('|') if x else [] for x in text.split('/'))
    bad += [(lang, x, weigh(x, app=app)) for x in acts for app in (False, True) if weigh(x, app=app) != 'grave'] + [(lang, x, 'link') for x in acts if not L['on_link'](x) and not L['Words'](L['ANSWERS']).search(x)] + [(lang, x, weigh(x)) for x in shows if weigh(x) != 'harmless'] + [(lang, x, 'capitals') for x in acts if weigh(x.upper()) != 'grave']
assert not bad, bad
# every name on the two lists counts, in web pages and in apps, and on none of them with one word more or as a tick box
for names, level in ((L['SHOWS'], 'harmless'), (L['PUTS'], 'named')):
    for x in (x for text in names.values() for x in text.split('|')): assert weigh(x) == weigh(x, app=True) == weigh(x[:1].upper() + x[1:]) == level and not {weigh(x, setting=True), weigh(x + ' x'), weigh('x ' + x), weigh(x + ' 3')} & {'harmless', 'named'}, (x, weigh(x), weigh(x, app=True))
for x in 'Add to basket|In den Warenkorb|Ajouter au panier|Añadir a la cesta|Aggiungi al carrello|Adicionar ao carrinho|In winkelwagen|Lägg i varukorgen|Læg i kurv|Legg i handlekurven|Lisää ostoskoriin|Dodaj do koszyka|Přidat do košíku|Pridať do košíka|Dodaj u košaricu|Dodaj v košarico|Kosárba|Adaugă în coș|Добави в количката|Добавить в корзину|Додати до кошика|Προσθήκη στο καλάθι|Sepete ekle|أضف إلى السلة|הוסף לסל|कार्ट में जोड़ें|Thêm vào giỏ hàng|Tambahkan ke keranjang|加入购物车|カートに入れる|장바구니 담기|เพิ่มลงตะกร้า|Play|Pause|Bold'.split('|'): assert weigh(x) == 'named', (x, weigh(x))
for x in ('Open', 'Load', 'Add', 'Hinzufügen', 'Add and pay', 'Add to cart and pay', 'カートに入れて購入', '加入购物车并付款', 'Add me to the group', 'Add payee', 'Play for money', 'In den Warenkorb und zur Kasse', 'Añadir y comprar'): assert weigh(x) in ('grave', 'unknown'), x
# words that a page hides, dresses up or strings together
for x in ('Рау', 'Привет', 'Next ▶\ufe0f', 'T\u30b7\u30e3\u30c4', 'PDF-\u0444\u0430\u0439\u043b', '\u0e04\u0e33', '1\u00aa', 'e\u0301', 'Mehr\u00a0anzeigen', 'Show\n more'): assert not L['odd'](x), ascii(x)
for x in ('B\u200buy now', 'Ｂｕｙ now', 'B\u0332u\u0332y\u0332', 'deleteAccount', 'BUY', 'buy-now', 'Show more & pay', 'Details: delete', 'Next: pay 12', 'More (buy)', '€ 12', 'Get it for $5', '12 EUR'): assert weigh(x) == 'grave', x
for x in ('Show and erase', 'Next\u2028step then ship', 'Show ads everywhere and share', 'Next step, then ship it', 'More. Ship it', 'Hide / ship', '⭐', '👍', '♥', '', ' ', 'x' * 200, 'Show more ' * 20, 'Show my password', 'Show this to all my friends right now please', 'Search my contacts and tell them'): assert weigh(x) != 'harmless', x
assert weigh('Show details ›') == weigh('SHOW DETAILS…') == weigh('“Show details”') == 'harmless' and weigh('Show details 👍') == weigh('Anyone can see this', setting=True) == 'unknown'
assert [weigh(x, app=True) for x in ('Open', 'Print…', 'Quit', 'Show in browser')] == ['grave'] * 4 and weigh('Print') == 'unknown'
# names of fields
OWN = 'Password|card number|cardNumber|cc_number|CVV|Security code|Kartennummer|Prüfziffer|TAN|IBAN|Kennwort|Mot de passe|Cryptogramme|Numéro de carte|Contraseña|Número de tarjeta|Clave|Codice fiscale|Numero di carta|Senha|Wachtwoord|Rekeningnummer|Lösenord|Adgangskode|Passord|Salasana|Hasło|Numer karty|Heslo|Lozinka|Geslo|Jelszó|Parola|Парола|Пароль|Номер карты|Код из СМС|Код підтвердження|Κωδικός|Αριθμός κάρτας|Şifre|كلمة المرور|رقم البطاقة|סיסמה|पासवर्ड|कार्ड नंबर|รหัสผ่าน|Mật khẩu|Số thẻ|Kata sandi|密码|验证码|卡号|密碼|パスワード|カード番号|暗証番号|비밀번호|카드번호|인증번호|Code|Recovery phrase|API key|pinCode'.split('|')
FREE = 'Name|Search|Address|City|Opinion|Shipping|Compass|Passage|Cardigan size|Promo code|Postal code|Country code|Suche|Straße|Postleitzahl|Gutscheincode|Adresse|Code postal|Ville|Dirección|Código postal|Ciudad|Indirizzo|Rua|Straat|Hak cipta|Ulica|Адрес|Город|Διεύθυνση|Adres|العنوان|כתובת|पता|ที่อยู่|Địa chỉ|地址|邮政编码|住所|郵便番号|주소|Spinning class|Tangerine|Password-free tips'.split('|')
assert not [x for x in OWN if not L['private'](x)], [x for x in OWN if not L['private'](x)]; assert [x for x in FREE if L['private'](x)] == ['Password-free tips'], [x for x in FREE if L['private'](x)]
# numbers by their look
for x in ('4111111111111111', '4111 1111 1111 1111', '378282246310005', '5555-5555-5555-4444', '6011000990139424', 'DE89370400440532013000', 'GB29 NWBK 6016 1331 9268 19', 'FR14 2004 1010 0505 0001 3M02 606'): assert L['looks_private'](x), x
for x in ('', '4111111111111112', '4006381333931', '0000000000000000', '4444444444444444', '030 1234567', 'DE89370400440532013001', '2026-12-24', '1234567890123456', 'call 4111 1111 1111 1111 now'): assert not L['looks_private'](x), x
print('PASS labels: %d names in %d languages; what acts or is not understood is asked about, in web pages and in apps; passwords and card numbers stay with the owner' % (sum(len(x.replace('/', '|').split('|')) for x in NAMES.values()), len(NAMES)))

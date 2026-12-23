/**
 * German UI texts (default language). This file defines the message keys;
 * every other language must provide the same keys (see en.ts).
 *
 * Placeholders in braces are filled in by t(), e.g. {count}. Plural messages
 * use { one, other } and pick the form from the `count` parameter.
 */

export interface Plural {
	zero?: string;
	one: string;
	other: string;
}

type Widen<T> = { [K in keyof T]: T[K] extends string ? string : T[K] extends Plural ? Plural : Widen<T[K]> };

const de = {
	common: {
		account: 'Konto',
		category: 'Kategorie',
		close: 'Schließen',
		quoted: '„{text}“',
		cancel: 'Abbrechen',
		delete: 'Löschen',
		add: 'Hinzufügen',
		name: 'Name',
		create: 'Anlegen',
		optional: 'optional',
		save: 'Speichern',
		saving: 'Speichert …'
	},
	nav: {
		accounts: 'Konten',
		reviewCount: '{count} zu prüfen',
		transactions: 'Buchungen',
		rules: 'Regeln',
		categories: 'Kategorien',
		overview: 'Übersicht',
		settings: 'Einstellungen',
		logout: 'Abmelden'
	},
	auth: {
		username: 'Nutzername',
		password: 'Passwort',
		welcomeBack: 'Willkommen zurück',
		loginIntro: 'Melde dich an, um dein Haushaltsbuch zu öffnen.',
		login: 'Anmelden',
		defaultHousehold: 'Unser Haushalt',
		welcome: 'Willkommen bei Budgie',
		setupIntro:
			'Lege deinen Haushalt und das erste Konto an. Die Startkategorien werden automatisch eingerichtet. Weitere Nutzer kannst du danach in den Einstellungen anlegen.',
		householdName: 'Name des Haushalts',
		yourName: 'Dein Name',
		passwordMin: 'Passwort (mindestens 8 Zeichen)',
		setup: 'Einrichten'
	},
	overview: {
		eyebrow: 'Monatsübersicht',
		emptyTitle: 'Noch keine Buchungen.',
		emptyLink: 'Verbinde deine Bank oder lade eine CSV-Datei hoch',
		emptyRest: ', dann füllt sich die Übersicht.',
		net: 'Saldo im Monat',
		savingsRate: '{rate} der Einnahmen übrig',
		noIncomeYet: 'Noch keine Einnahmen in diesem Monat',
		income: 'Einnahmen',
		carryTitle: 'Gehalt vom Monatsende zählt für den Folgemonat. Einstellbar unter Einstellungen.',
		carry: 'davon {amount} aus dem Vormonat',
		expenses: 'Ausgaben',
		uncategorized: { one: 'hat noch keine Kategorie.', other: 'haben noch keine Kategorie.' },
		categorizeNow: 'Jetzt zuordnen',
		expensesByCategory: 'Ausgaben nach Kategorie',
		noExpenses: 'Keine Ausgaben in diesem Monat.',
		total: 'Gesamt',
		noIncome: 'Keine Einnahmen in diesem Monat.',
		transfers: 'Umbuchungen zwischen eigenen Konten: {amount} (nicht mitgezählt)',
		history: 'Verlauf der letzten 12 Monate'
	},
	transactions: {
		allAccounts: 'Alle Konten',
		allCategories: 'Alle Kategorien',
		allOfMain: 'alle',
		count: { one: '{count} Buchung', other: '{count} Buchungen' },
		search: 'Suche',
		filters: 'Filter',
		filtersActive: 'Filter, {count} aktiv',
		resetFilters: 'Zurücksetzen',
		filtersDone: 'Fertig',
		searchAllMonths: 'In allen Monaten suchen',
		searchPlaceholder: 'Empfänger, Händler, Zweck, Name oder Notiz suchen',
		direction: 'Geldrichtung',
		directionAll: 'Alle',
		directionIn: 'Eingänge',
		directionOut: 'Ausgänge',
		hideTransfers: 'Umbuchungen ausblenden',
		empty: 'Keine Buchungen für diese Filter.',
		rowLabel: '{payee}, {amount} – Details anzeigen',
		viaPaypal: 'über PayPal',
		suggestionTitle: 'Vorschlag der KI mit einem Klick übernehmen: {category}',
		suggestion: 'Vorschlag:',
		accept: 'Übernehmen',
		confirmTitle: 'Passt – Zuordnung bestätigen. Die KI lernt daraus.',
		confirm: 'Zuordnung bestätigen',
		loadMore: 'Weitere laden'
	},
	manual: {
		new: 'Neue Buchung',
		editTitle: 'Buchung bearbeiten',
		direction: 'Art der Buchung',
		amount: 'Betrag',
		amountInvalid: 'Gib einen Betrag über 0 ein, z. B. 12,50.',
		description: 'Beschreibung',
		date: 'Datum',
		newCashAccount: 'Bargeld (wird angelegt)',
		categoryAuto: 'Wird automatisch zugeordnet',
		cashHint:
			'Markiere Bargeldabhebungen am Automaten in ihren Details als Umbuchung. Sonst zählt das Geld doppelt: einmal als Abhebung, einmal als Barausgabe.',
		edit: 'Bearbeiten',
		deleteConfirm: 'Wirklich endgültig löschen?',
		deleteYes: 'Ja, löschen'
	},
	detail: {
		sourceManual: 'Manuell erfasst',
		enteredAt: 'Erfasst am',
		bookingMonthNote: 'Buchungsmonat',
		nextMonthNote: 'Folgemonat',
		ruleCreatedLater: 'Regel angelegt. Sie gilt ab dem nächsten Import.',
		payer: 'Auftraggeber',
		payee: 'Empfänger',
		sourceUnknown: 'Unbekannt',
		byTransfer: 'Automatisch als Umbuchung erkannt (eigene IBAN)',
		markTransfer: 'Als Umbuchung markieren',
		sourceFints: 'FinTS-Abruf',
		sourceCsv: 'CSV-Import',
		closeDetails: 'Details schließen',
		transaction: 'Buchung',
		closeEsc: 'Schließen (Esc)',
		manual: 'Manuell zugeordnet',
		byRule: 'Per Regel zugeordnet',
		manageRules: 'Regeln verwalten',
		byAi: 'Von der KI zugeordnet',
		aiConfidence: 'Sicherheit der KI',
		confident: '{confidence} sicher',
		noCategory: 'Noch keine Kategorie',
		looksRight: 'Passt',
		budgetMonth: 'Budgetmonat',
		autoCountsFor: 'Automatisch: zählt für {month}.',
		budgetHint: 'Gehalt zum Monatsende kann automatisch dem Folgemonat zugerechnet werden.',
		purpose: 'Verwendungszweck',
		details: 'Details',
		bookingDate: 'Buchungstag',
		valueDate: 'Wertstellung',
		balanceAfter: 'Saldo danach',
		bookingText: 'Buchungstext',
		mandateId: 'Mandatsreferenz',
		creditorId: 'Gläubiger-ID',
		endToEnd: 'End-to-End-Referenz',
		source: 'Quelle',
		importedAt: 'Importiert am',
		csvNoSepa: 'Der CSV-Export der ING enthält keine IBAN und keine SEPA-Referenzen. Per FinTS abgerufene Buchungen zeigen sie hier an.',
		customName: 'Eigener Name',
		customNamePlaceholder: 'z. B. was bei Amazon gekauft wurde',
		originalName: 'Original: {name}',
		clearCustomName: 'Eigenen Namen entfernen',
		note: 'Notiz',
		notePlaceholder: 'Eigene Notiz zu dieser Buchung',
		createRule: 'Regel aus dieser Buchung erstellen',
		newRule: 'Neue Regel',
		matchesThis: 'Passt auf diese Buchung',
		notMatchesThis: 'Passt nicht auf diese Buchung',
		applyNow: 'Gleich auf passende Buchungen anwenden',
		manualNeverOverwritten: 'Manuell zugeordnete Buchungen werden nie überschrieben.'
	},
	source: {
		ai: 'KI',
		manual: 'manuell',
		rule: 'Regel',
		llm: 'KI',
		model: 'KI',
		modelTitle: 'Von der KI zugeordnet, {confidence} sicher',
		llmTitle: 'Vom lokalen Sprachmodell zugeordnet',
		transfer: 'Umbuchung',
		transferTitle: 'Automatisch als Umbuchung zwischen eigenen Konten erkannt'
	},
	payeeLogo: {
		edit: 'Logo ändern',
		title: 'Eigenes Logo',
		household: 'Gilt für den ganzen Haushalt.',
		preview: 'Vorschau des neuen Logos',
		unsaved: 'Noch nicht gespeichert',
		website: 'Website',
		websitePlaceholder: 'beispiel.de',
		fetch: 'Logo holen',
		fetching: 'Wird geholt …',
		fetchHint: 'Der Budgie-Server ruft die Website dafür einmal auf.',
		upload: 'Bild hochladen',
		pattern: 'Gilt für Empfänger mit',
		match: 'Passt zu dieser Buchung',
		noMatch: 'Passt nicht zu dieser Buchung',
		tooShort: 'Mindestens 2 Buchstaben oder Ziffern',
		shadowed: 'Das genauere Logo für „{pattern}“ hat hier weiter Vorrang',
		remove: 'Eigenes Logo entfernen',
		tooLarge: 'Das Bild ist größer als 5 MB',
		unreadable: 'Das Bild lässt sich nicht lesen. Möglich sind PNG, JPEG, WebP, GIF, ICO und SVG.'
	},
	budgetMenu: {
		auto: 'Automatisch',
		autoHint: 'Gehalt zum Monatsende zählt für den Folgemonat',
		bookingMonth: 'Buchungsmonat',
		nextMonth: 'Folgemonat',
		countsFor: 'Zählt für {month}',
		countsForShort: 'zählt für {month}',
		set: 'Budgetmonat festlegen',
		title: 'Zählt im Monat',
		now: 'jetzt {month}'
	},
	categorySelect: {
		search: 'Kategorie suchen …',
		choose: 'Kategorie wählen',
		none: '– ohne Kategorie –'
	},
	import: {
		new: 'neu',
		duplicate: 'schon vorhanden',
		byRule: 'per Regel zugeordnet',
		autoAccount: 'Konto automatisch über die IBAN erkennen',
		csvHint: 'Budgie erkennt CSV-Exporte von {banks} automatisch. Dateien anderer Banken ordnest du einmal den Spalten zu.',
		importing: 'Importiere …',
		drop: 'CSV-Dateien hierher ziehen',
		orClick: 'oder klicken, um Dateien auszuwählen',
		into: 'Importieren in',
		newAccount: 'Neues Konto',
		categorize: 'Zuordnen'
	},
	bank: {
		confirmRemove: 'Zugang „{name}“ entfernen? Konten und Buchungen bleiben erhalten.',
		never: 'noch nie',
		notConfigured: 'FinTS ist noch nicht eingerichtet. Es fehlt in der',
		login: 'Zugang ••••{hint}',
		syncRunning: 'Abruf läuft',
		syncAccount: 'Konto {done} von {total}',
		syncTitle: 'Umsätze abrufen · {name}',
		more: 'Weitere Aktionen',
		add: 'Bankzugang hinzufügen',
		addSubtitle: 'Die PIN gibst du erst beim Abruf ein.',
		removeTitle: 'Bankzugang entfernen',
		changeTanBody: 'Beim nächsten Abruf fragt Budgie dich erneut nach dem TAN-Verfahren (bisher: {name}).',
		toBookings: 'Zu den Buchungen',
		done: 'Fertig',
		steps: { label: 'Ablauf', pin: 'PIN', approval: 'Freigabe', result: 'Ergebnis' },
		remove: 'Entfernen',
		pin: 'PIN fürs Online-Banking',
		since: 'Ab Datum',
		fetch: 'Abrufen',
		sinceHint: 'Ohne Datum holt Budgie beim ersten Mal die letzten 90 Tage, danach ab dem letzten Abruf.',
		approveInApp: 'Bitte in der Banking-App freigeben',
		waiting: 'Budgie wartet auf die Freigabe und macht dann automatisch weiter.',
		enterTan: 'TAN eingeben',
		tanImage: 'TAN-Grafik',
		send: 'Senden',
		retry: 'Noch einmal',
		cancelled: 'Abruf abgebrochen.',
		from: 'ab {date}',
		res: {
			newCount: { zero: 'Keine neuen Buchungen', one: '{count} neue Buchung', other: '{count} neue Buchungen' },
			categorized: '{count} automatisch zugeordnet',
			duplicates: '{count} schon vorhanden',
			accounts: { one: '{count} Konto', other: '{count} Konten' },
			newShort: '+{count} neu',
			categorizedShort: '{count} zugeordnet',
			withoutNew: { one: '{count} Konto ohne neue Buchungen', other: '{count} Konten ohne neue Buchungen' },
			existing: '{name} · {count} vorhanden',
			skipped: '{name}: {reason}'
		},
		loginNumber: 'Zugangsnummer',
		loginPlaceholder: '10-stellig, wie beim Login',
		saveLogin: 'Zugang speichern',
		ingHint: 'Für die ING sind Bankleitzahl und FinTS-Server schon eingestellt. Die Zugangsnummer wird verschlüsselt gespeichert.',
		chooseBankFirst: 'Bitte zuerst die Bank auswählen.',
		changeTan: 'TAN-Verfahren ändern',
		chooseMedium: 'TAN-Gerät wählen',
		chooseMechanism: 'TAN-Verfahren wählen',
		chooseMediumHint: 'Deine Bank kennt mehrere Geräte für TANs. Welches möchtest du nutzen?',
		chooseMechanismHint: 'Deine Bank bietet mehrere Verfahren an. Budgie merkt sich die Wahl für diesen Zugang.',
		tanMedium: 'TAN-Gerät',
		tanMechanism: 'TAN-Verfahren',
		appApproval: 'Freigabe in der App',
		continue: 'Weiter',
		flickerCode: 'Flickercode für chipTAN (manuell eingeben):',
		bank: 'Bank',
		loginName: 'Anmeldename',
		loginNamePlaceholder: 'wie beim Online-Banking',
		loginNameTitle: 'Zugangsnummer, Anmeldename, Legitimations-ID oder VR-NetKey',
		advanced: 'Erweitert',
		serverUrl: 'FinTS-Adresse',
		customerId: 'Kunden-ID',
		noServerUrl:
			'Für diese Bank kennt Budgie keine FinTS-Adresse. Du findest sie meist in der Hilfe deiner Bank unter „FinTS“ oder „HBCI PIN/TAN“.',
		encryptedHint:
			'Der Anmeldename wird verschlüsselt gespeichert. Die PIN wird nur gespeichert, wenn du den automatischen Abruf einschaltest, und dann ebenfalls verschlüsselt.',
		bankCode: 'BLZ',
		changeBank: 'Ändern',
		searchPlaceholder: 'Bank, Ort, BLZ oder BIC',
		search: 'Bank suchen',
		noServerUrlShort: 'keine FinTS-Adresse bekannt',
		notFound: 'Keine Bank gefunden. Tipp: Die Bankleitzahl steht in deiner IBAN an Stelle 5 bis 12.',
		auto: {
			title: 'Automatischer Abruf',
			intro: 'Budgie ruft neue Umsätze im Hintergrund ab und ordnet sie wie bei einem manuellen Abruf Kategorien zu.',
			interval: 'Intervall',
			menu: 'Automatischer Abruf …',
			modalTitle: 'Automatischer Abruf · {name}',
			summary: 'Automatisch alle {hours} Std.',
			nextShort: 'nächster Abruf {when}',
			needsPin: 'Für den automatischen Abruf fehlt die PIN.',
			every: 'alle {hours} Std.',
			pin: 'Online-Banking-PIN',
			pinNote:
				'Die PIN wird mit dem geheimen Schlüssel dieses Servers (BUDGIE_SECRET_KEY) verschlüsselt gespeichert und gelöscht, sobald du den automatischen Abruf ausschaltest. Wer Zugriff auf den Server und den Schlüssel hat, könnte sie lesen.',
			enable: 'Einschalten',
			savePin: 'PIN speichern',
			enableFirstHint:
				'Ruf zuerst einmal manuell ab, damit Budgie die Einstellungen deiner Bank kennt. Danach startet der automatische Abruf.',
			paused: {
				tan_required: 'Deine Bank hat eine TAN/Freigabe verlangt. Ruf einmal manuell ab, dann geht es weiter.',
				pin_rejected: 'Die Bank hat die PIN abgelehnt. Der automatische Abruf wurde pausiert und die PIN gelöscht. Gib sie erneut ein.',
				locked: 'Dein Bankzugang ist vorübergehend gesperrt. Entsperre ihn im Online-Banking und ruf dann manuell ab, damit es weitergeht.',
				manual_sync_required: 'Starte den ersten Abruf manuell. Danach läuft der automatische Abruf weiter.'
			}
		}
	},
	csv: {
		notPresent: '– nicht vorhanden –',
		column: 'Spalte {n}',
		modalTitle: 'Spalten zuordnen · {name}',
		introBefore: 'Das Format von',
		introAfter: 'kennt Budgie noch nicht. Sag einmal, welche Spalte was enthält.',
		dateFormat: 'Datumsformat',
		numberFormat: 'Zahlenformat',
		needAmount: 'Bitte den Betrag zuordnen, entweder als eine Spalte mit Vorzeichen oder getrennt nach Soll und Haben.',
		saveAs: 'Als Vorlage speichern',
		saveAsPlaceholder: 'optional, z. B. Name der Bank',
		saveAsHint: 'Mit Vorlage erkennt Budgie Dateien mit denselben Spalten künftig von selbst.',
		import: 'Importieren',
		field: {
			booking_date: 'Buchungsdatum',
			value_date: 'Wertstellung',
			payee: 'Empfänger / Auftraggeber',
			purpose: 'Verwendungszweck',
			booking_text: 'Buchungstext / Art',
			amount: 'Betrag (mit Vorzeichen)',
			debit: 'Soll / Ausgang',
			credit: 'Haben / Eingang',
			balance: 'Saldo danach',
			counterparty_iban: 'IBAN Gegenkonto',
			currency: 'Währung'
		}
	},
	categories: {
		kind: {
			expense: 'Ausgabe',
			income: 'Einnahme',
			transfer: 'Umbuchung'
		},
		newName: 'Neuer Name',
		confirmDeleteMain:
			'„{name}“ mit allen Unterkategorien löschen? Zugeordnete Buchungen werden wieder unkategorisiert, passende Regeln gelöscht.',
		confirmDelete: '„{name}“ löschen? Zugeordnete Buchungen werden wieder unkategorisiert, passende Regeln gelöscht.',
		intro: 'Buchungen werden immer einer Unterkategorie zugeordnet. Die Art legt fest, ob sie als Ausgabe, Einnahme oder Umbuchung zählt.',
		kindLabel: 'Art',
		rename: 'Umbenennen',
		actions: 'Aktionen für „{name}“',
		mainCategory: 'Hauptkategorie',
		moveMenu: 'Verschieben…',
		mergeMenu: 'Zusammenlegen…',
		moveTitle: '„{name}“ verschieben',
		mergeTitle: '„{name}“ zusammenlegen',
		move: 'Verschieben',
		merge: 'Zusammenlegen',
		targetMain: 'Ziel-Hauptkategorie',
		targetSub: 'Ziel-Unterkategorie',
		chooseTarget: 'Kategorie wählen',
		kindNote: 'Die Buchungen zählen danach als {to} statt als {from}.',
		moveConflict:
			'„{target}“ hat schon eine Unterkategorie „{name}“. Du kannst beide zusammenlegen: Alle Buchungen und Regeln gehen dorthin, diese hier wird entfernt. Das lässt sich nicht rückgängig machen.',
		mergeSummary:
			'Alle Buchungen und Regeln von „{name}“ gehen an „{target}“, „{name}“ wird entfernt. Das lässt sich nicht rückgängig machen.',
		mergeCombined: {
			one: 'Diese Unterkategorie gibt es in beiden, sie wird zusammengelegt: {names}.',
			other: 'Diese Unterkategorien gibt es in beiden, sie werden zusammengelegt: {names}.'
		},
		mergeMoved: 'Die Unterkategorien wandern zu „{target}“.',
		mergeMovedRest: 'Die übrigen Unterkategorien wandern zu „{target}“.',
		newSub: 'Neue Unterkategorie',
		newMain: 'Neue Hauptkategorie'
	},
	rules: {
		field: {
			payee: 'Empfänger oder Sender',
			recipient: 'Empfänger (Ausgang)',
			sender: 'Sender (Eingang)',
			purpose: 'Verwendungszweck',
			any: 'Name oder Zweck'
		},
		match: {
			contains: 'enthält',
			equals: 'ist genau',
			starts_with: 'beginnt mit',
			regex: 'passt zu Regex'
		},
		created: { one: 'Regel angelegt, {count} Buchung zugeordnet.', other: 'Regel angelegt, {count} Buchungen zugeordnet.' },
		fieldLabel: 'Feld',
		condition: 'Bedingung',
		text: 'Text',
		textPlaceholder: 'z. B. REWE',
		create: 'Regel anlegen',
		confirmDelete: 'Regel „{pattern}“ löschen? Bereits zugeordnete Buchungen behalten ihre Kategorie.',
		reapplied: { one: '{count} Buchung neu zugeordnet.', other: '{count} Buchungen neu zugeordnet.' },
		intro: 'Regeln ordnen Buchungen beim Import zu. Höhere Priorität gewinnt, manuelle Zuordnungen bleiben unangetastet.',
		applyOpen: 'Auf offene Buchungen anwenden',
		recomputeTitle: 'Auch Zuordnungen durch Regeln neu berechnen, manuelle bleiben',
		recompute: 'Alles neu berechnen',
		if: 'Wenn',
		then: 'dann',
		priority: 'Priorität',
		prio: 'Prio',
		hits: 'Treffer',
		active: 'Aktiv',
		inactive: 'Inaktiv',
		activeLabel: 'Regel aktiv',
		empty: 'Noch keine Regeln. Lege eine an oder ordne unter „Buchungen“ zu und setze dort den Haken für Regeln.'
	},
	settings: {
		languageAuto: 'Automatisch',
		language: 'Sprache',
		userCreated: 'Nutzer angelegt.',
		confirmDeleteUser: 'Nutzer „{name}“ löschen?',
		userDeleted: 'Nutzer gelöscht.',
		passwordChanged: 'Passwort geändert.',
		createUser: 'Nutzer anlegen',
		changePassword: 'Passwort ändern',
		currentPassword: 'Aktuelles Passwort',
		newPassword: 'Neues Passwort',
		change: 'Ändern'
	},
	settingsPage: {
		subtitle: 'Nur das, was für den ganzen Haushalt oder für dich gilt.',
		calcTitle: 'So rechnet Budgie',
		salaryText: {
			one: 'Eingänge am letzten Tag eines Monats zählen für den nächsten.',
			other: 'Eingänge in den letzten {count} Tagen eines Monats zählen für den nächsten.'
		},
		transfersTitle: 'Umbuchungen automatisch erkennen',
		transfersText: 'Überweisungen zwischen eigenen Konten. Derzeit {count} erkannt.',
		salaryDetails: 'Kategorien und Auftraggeber',
		ownAccounts: 'Eigene Konten',
		categoryCount: { one: '{count} Kategorie', other: '{count} Kategorien' },
		payerCount: { one: '{count} Auftraggeber', other: '{count} Auftraggeber' },
		accountCount: { zero: 'Keine', one: '{count} Konto', other: '{count} Konten' },
		none: 'Keine',
		usersTitle: 'Wer Budgie nutzt',
		admin: 'Admin',
		member: 'Mitglied',
		userActions: 'Aktionen für „{name}“',
		addPerson: 'Person hinzufügen',
		deleteTitle: 'Person löschen',
		deleteText: '„{name}“ löschen? Die Person kann sich danach nicht mehr anmelden.',
		mineTitle: 'Nur für mich',
		languageNow: '„Automatisch“ ist in diesem Browser {browser}.'
	},
	automation: {
		tab: 'Automatik',
		tabsLabel: 'Bereiche der Kategorien',
		areaIntro: 'Wohin deine Buchungen sortiert werden, und wie.',
		title: 'So findet Budgie die passende Kategorie',
		hint: 'Von oben nach unten. Was du selbst zuordnest, bleibt immer bestehen.',
		rules: 'Deine Regeln',
		activeRules: { zero: 'Noch keine aktiven Regeln', one: '{count} aktive Regel', other: '{count} aktive Regeln' },
		showRules: 'Regeln ansehen',
		model: 'Gelernte KI',
		learned: { one: 'Gelernt aus {count} deiner Buchungen', other: 'Gelernt aus {count} deiner Buchungen' },
		accuracy: '{value} Trefferquote',
		accuracyLater: 'Trefferquote ab 20 Zuordnungen von Hand',
		train: 'Neu trainieren',
		aiDisabled: 'Die KI ist ausgeschaltet (BUDGIE_AI_ENABLED=false).',
		llm: 'Sprachmodell',
		llmHelps: 'Hilft, wenn die gelernte KI unsicher ist',
		state: { ready: 'Bereit', off: 'Aus', error: 'Fehler', running: 'Arbeitet' },
		sortTitle: 'Offene Buchungen noch einmal sortieren',
		open: {
			zero: 'Alle Buchungen haben eine Kategorie.',
			one: '{count} Buchung hat noch keine Kategorie.',
			other: '{count} Buchungen haben noch keine Kategorie.'
		},
		sort: 'Jetzt sortieren',
		sortHint: 'Sortiert Buchungen ohne Kategorie und bewertet Zuordnungen der gelernten KI neu, die noch niemand bestätigt hat.',
		transfersFirst: 'Erkannte Umbuchungen zwischen eigenen Konten werden schon vor den Regeln zugeordnet und von ihnen nicht geändert.'
	},
	budget: {
		saved: {
			one: 'Gespeichert. {count} Buchung zählt jetzt für den Folgemonat.',
			other: 'Gespeichert. {count} Buchungen zählen jetzt für den Folgemonat.'
		},
		intro:
			'Das Gehalt kommt zum Monatsende, gelebt wird davon im Folgemonat. Gehaltseingänge aus den letzten Tagen eines Monats zählen deshalb in Übersicht und Monatssummen für den nächsten Monat. Der Buchungstag bleibt erhalten.',
		shift: 'Gehalt dem Folgemonat zuordnen',
		shiftedCount: { one: '{count} Buchung derzeit verschoben', other: '{count} Buchungen derzeit verschoben' },
		window: 'Zeitraum zum Monatsende',
		windowHint: { one: 'Eingänge am letzten Tag eines Monats', other: 'Eingänge in den letzten {count} Tagen eines Monats' },
		fewerDays: 'Weniger Tage',
		days: { one: 'Tag', other: 'Tage' },
		moreDays: 'Mehr Tage',
		categories: 'Als Gehalt zählen diese Kategorien',
		categoriesHint: 'Buchungen in Ausgaben- und Umbuchungskategorien werden nie verschoben.',
		payers: 'Auftraggeber',
		payersHint: 'Eingänge von diesen Auftraggebern zählen immer als Gehalt (Teil des Namens genügt).',
		removePayer: '{name} entfernen',
		payerPlaceholder: 'z. B. Arbeitgeber AG',
		addPayer: 'Auftraggeber hinzufügen',
		autoDetect: 'Automatisch erkennen',
		autoDetectHint:
			'Für Buchungen ohne Kategorie: Buchungstext „Gehalt/Rente“ oder ein Auftraggeber, der auch in anderen Monaten zum Monatsende einen ähnlichen Betrag überweist.',
		perTransaction: 'Einzelne Buchungen legst du in der Buchungsliste über das Kalender-Symbol fest.'
	},
	transfers: {
		title: 'Umbuchungen',
		intro:
			'Überweisungen zwischen deinen eigenen Konten sind weder Einnahme noch Ausgabe. Mit „Umbuchungen ausblenden“ verschwinden sie aus der Buchungsliste, die Summen in der Übersicht zählen sie nie mit.',
		autoDetectHint:
			'Die Erkennung nutzt die IBAN der Gegenseite, die der FinTS-Abruf mitliefert. CSV-Exporte enthalten sie oft nicht. Dann ordnest du die Kategorie „Umbuchungen“ von Hand oder über eine Regel zu.',
		ownAccounts: 'Deine Konten in Budgie',
		noOwnAccounts: 'Noch keine Konten mit IBAN',
		extra: 'Weitere eigene Konten',
		extraHint: 'Eigene Konten, die nicht in Budgie geführt werden, z. B. ein Sparkonto bei einer anderen Bank.',
		namePlaceholder: 'Name, z. B. Tagesgeld bei Bank X',
		extraPlaceholder: 'IBAN',
		accountName: 'Name des Kontos',
		ibanLabel: 'IBAN des Kontos',
		addIban: 'Konto hinzufügen',
		removeAccount: '{name} entfernen',
		saved: {
			one: 'Gespeichert. {count} Buchung neu zugeordnet.',
			other: 'Gespeichert. {count} Buchungen neu zugeordnet.'
		}
	},
	ai: {
		trained: 'KI neu trainiert und offene Buchungen neu eingeordnet.',
		recategorizedLlm: '{assigned} zugeordnet, {suggested} Vorschläge, {queued} gehen an das Sprachmodell.',
		recategorized: '{assigned} zugeordnet, {suggested} Vorschläge.',
		disabled: 'Ausgeschaltet',
		intro:
			'Läuft komplett auf deinem Server. Jede Zuordnung, die du änderst oder mit dem Haken bestätigst, ist ein Lernbeispiel. Ab {threshold} Sicherheit ordnet die KI selbst zu, darunter macht sie einen Vorschlag.',
		lastTrained: 'Zuletzt trainiert {when}.',
		notTrained: 'Noch nicht trainiert. Das passiert beim ersten Import automatisch.',
		llmOff: 'Aus. Optional über Ollama zuschaltbar, siehe README („docker compose --profile ai“ und BUDGIE_OLLAMA_URL).',
		llmReady: '{model} ist bereit.',
		llmRunning: 'Arbeitet gerade: {done} von {total} Buchungen eingeordnet …'
	},
	merchants: {
		add: { amazon: 'Amazon-Konto hinzufügen', paypal: 'PayPal-Konto hinzufügen' },
		nameLabel: 'Name des Händlerkontos',
		stats: {
			orders: { one: '{count} Bestellung', other: '{count} Bestellungen' },
			linked: '{count} zugeordnet',
			suggested: { one: '{count} Vorschlag offen', other: '{count} Vorschläge offen' },
			period: 'Zeitraum {from} – {to}',
			lastImport: 'Letzter Import {when}',
			neverImported: 'Noch nichts importiert'
		},
		advanced: 'Erweitert',
		patternLabel: 'Suchmuster für Buchungen',
		patternHint:
			'Budgie prüft nur Buchungen, deren Empfänger oder Verwendungszweck zu diesem Muster passen (regulärer Ausdruck, Groß- und Kleinschreibung egal). Standard: {pattern}',
		save: 'Speichern',
		edit: 'Bearbeiten',
		deleteConfirm: '„{name}“ mit allen Bestellungen und Zuordnungen löschen? Die Buchungen bleiben erhalten.',
		deleteYes: 'Endgültig löschen'
	},
	merchantImport: {
		importing: 'Importiere …',
		toTransactions: 'Zu den Buchungen',
		upload: 'Datei hochladen'
	},
	review: {
		back: 'Zu prüfen',
		notFound: 'Händlerkonto nicht gefunden',
		page: {
			amazon: 'Amazon-Bestellungen zuordnen',
			paypal: 'PayPal-Zahlungen zuordnen',
			amazonIntro: 'Bestätige Vorschläge und ordne Bestellungen ohne Buchung von Hand zu.',
			paypalIntro: 'Bestätige Vorschläge und ordne Zahlungen ohne Buchung von Hand zu.'
		},
		cardDone: 'Alles zugeordnet.',
		title: 'Zuordnen',
		summary: {
			suggestions: { one: '{count} Vorschlag', other: '{count} Vorschläge' },
			open: { one: '{count} ohne Buchung', other: '{count} ohne Buchung' }
		},
		loading: 'Lade Zuordnungen …',
		suggestionsTitle: 'Vorschläge',
		confirmAll: 'Alle bestätigen ({count})',
		confirmSure: 'Alle eindeutigen bestätigen ({count})',
		conflict: 'Mehrere Buchungen passen – bitte einzeln prüfen',
		bank: 'Buchung',
		openTitle: 'Ohne Buchung',
		candidates: { one: 'Passende Buchung', other: 'Passende Buchungen' },
		assign: 'Zuordnen',
		search: 'Buchung suchen',
		searchOther: 'Andere Buchung suchen',
		searchLabel: 'Buchung suchen',
		searchPlaceholder: 'Empfänger oder Verwendungszweck',
		sameAmount: 'Ausgaben mit gleichem Betrag. Tippe, um alle Ausgaben zu durchsuchen.',
		searchEmpty: 'Keine Buchung gefunden',
		searching: 'Suche …',
		showAll: 'Alle anzeigen ({count})',
		showLess: 'Weniger anzeigen',
		moreItems: { one: '+ {count} weiterer Artikel', other: '+ {count} weitere Artikel' },
		capped: 'Gezeigt werden die ersten {shown} von {total}.',
		amazon: {
			order: 'Bestellung',
			suggestionsHint: 'Betrag und Datum passen. Prüfe die Paare und bestätige sie.',
			openHint: 'Bestellungen aus dem Zeitraum deiner Buchungen, zu denen noch keine Buchung zugeordnet ist.',
			done: 'Alle Bestellungen sind zugeordnet. Hier gibt es nichts mehr zu prüfen.'
		},
		paypal: {
			order: 'Zahlung',
			suggestionsHint: 'Betrag und Datum passen. Prüfe die Paare und bestätige sie.',
			openHint: 'Zahlungen aus dem Zeitraum deiner Buchungen, zu denen noch keine Buchung zugeordnet ist.',
			done: 'Alle Zahlungen sind zugeordnet. Hier gibt es nichts mehr zu prüfen.'
		}
	},
	reviewPage: {
		tabAll: 'Alle Buchungen',
		tabReview: 'Zu prüfen',
		subtitle: 'Alles, was auf dich wartet, an einer Stelle.',
		loading: 'Lade …',
		unsureTitle: 'KI ist unsicher',
		ordersTitle: 'Bestellung zuordnen',
		ordersCount: { one: '{count} Vorschlag aus {names}', other: '{count} Vorschläge aus {names}' },
		openTitle: 'Noch ohne Kategorie',
		more: '{count} weitere anzeigen',
		change: 'Ändern',
		conflict: 'Mehrere passen, bitte genau prüfen',
		merchantPage: 'Alle Zuordnungen für {name}',
		doneTitle: 'Alles erledigt',
		doneText: 'Gerade wartet nichts auf dich.',
		toAll: 'Zu allen Buchungen'
	},
	amazon: {
		title: 'Amazon-Bestellungen',
		intro: 'Lade deinen Bestellverlauf hoch. Budgie ordnet Buchungen den Bestellungen zu und zeigt die Artikel in der Buchung.',
		stepsTitle: 'So bekommst du die Datei',
		step1: 'Öffne bei Amazon „Meine Daten anfordern“ (Link unten) und melde dich an.',
		step2: 'Wähle „Ihre Bestellungen“ und fordere die Daten an.',
		step3: 'Nach einigen Tagen kommt eine E-Mail. Lade die ZIP-Datei herunter und lade sie hier hoch, ohne sie zu entpacken.',
		openLink: 'Amazon: Meine Daten anfordern',
		drop: 'ZIP- oder CSV-Datei hier ablegen',
		stat: {
			ordersNew: { one: 'Bestellung neu', other: 'Bestellungen neu' },
			ordersUpdated: { one: 'aktualisiert', other: 'aktualisiert' },
			items: { one: 'Artikel', other: 'Artikel' },
			refunds: { one: 'Erstattung', other: 'Erstattungen' },
			linked: { one: 'automatisch zugeordnet', other: 'automatisch zugeordnet' },
			suggested: { one: 'Vorschlag zu prüfen', other: 'Vorschläge zu prüfen' }
		}
	},
	paypal: {
		title: 'PayPal-Zahlungen',
		intro:
			'Auf dem Kontoauszug steht bei PayPal nur „PayPal“. Mit deinem Aktivitätsbericht zeigt Budgie den echten Händler und nutzt ihn für die Kategorisierung.',
		stepsTitle: 'So bekommst du die Datei',
		step1: 'Öffne bei PayPal „Aktivitäten“ (Link unten) und wähle „Herunterladen“.',
		step2: 'Wähle „Alle Transaktionen“, den Zeitraum und als Format „CSV“.',
		step3: 'Lade die CSV-Datei hier hoch. Eine ZIP-Datei mit der CSV geht auch.',
		openLink: 'PayPal: Aktivitäten öffnen',
		drop: 'CSV- oder ZIP-Datei hier ablegen',
		stat: {
			ordersNew: { one: 'Zahlung neu', other: 'Zahlungen neu' },
			ordersUpdated: { one: 'aktualisiert', other: 'aktualisiert' },
			items: { one: 'Artikel', other: 'Artikel' },
			refunds: { one: 'Erstattung', other: 'Erstattungen' },
			linked: { one: 'automatisch zugeordnet', other: 'automatisch zugeordnet' },
			suggested: { one: 'Vorschlag zu prüfen', other: 'Vorschläge zu prüfen' }
		}
	},
	orders: {
		title: 'Bestellung',
		titlePaypal: 'PayPal-Zahlung',
		paypalCode: 'PayPal-Transaktionscode',
		suggestion: 'Vorschlag',
		suggestionHint: 'Passt nach Betrag und Datum',
		matches: 'Passt',
		matchesNot: 'Passt nicht',
		remove: 'Zuordnung entfernen',
		refunded: 'Erstattet {amount}',
		total: 'Summe',
		noItems: 'Keine Artikel gespeichert',
		methodNumber: 'Über die Bestellnummer erkannt',
		methodReference: 'Über Bankreferenz oder Transaktionscode erkannt',
		methodManual: 'Von Hand zugeordnet',
		assign: 'Bestellung zuordnen',
		searchLabel: 'Bestellung suchen',
		searchPlaceholder: 'Bestellnummer, Händler oder Artikel',
		sameAmount: 'Bestellungen mit gleichem Betrag. Tippe, um alle zu durchsuchen.',
		methodAmount: 'Passt nach Betrag und Datum',
		searchEmpty: 'Keine Bestellung gefunden',
		searching: 'Suche …',
		alreadyLinked: 'schon zugeordnet',
		listConfirmed: 'Bestellung zugeordnet',
		listSuggested: 'Bestellung vorgeschlagen'
	},
	accountsPage: {
		title: 'Konten',
		subtitle: 'Woher deine Buchungen kommen.',
		addBank: 'Bankzugang',
		addCsv: 'CSV-Datei hochladen',
		upload: 'Datei hochladen',
		autoEvery: 'Ruft alle {hours} Std. ab',
		lastFetched: 'zuletzt abgerufen {when}',
		neverFetched: 'noch nicht abgerufen',
		perCsv: 'Per CSV-Datei',
		byHand: 'Von Hand erfasst',
		notYourConnection: 'Nicht mit einem Bankzugang von dir verbunden',
		noAccountsYet: 'Noch keine Konten. Sie erscheinen nach dem ersten Abruf.',
		start: {
			title: 'Noch keine Konten',
			noBankTitle: 'Noch kein Bankkonto',
			bank: 'Verbinde deine Bank, dann ruft Budgie die Umsätze direkt ab (FinTS).',
			csv: 'Oder lade eine CSV-Datei aus deinem Online-Banking hoch. Das Konto wird dabei angelegt.'
		},
		open: 'Konto {name} öffnen',
		noIban: 'ohne IBAN',
		shared: 'Gemeinsam',
		private: 'Privat',
		privateFor: 'Privat: {names}',
		accountSaved: 'Konto gespeichert.',
		visibility: 'Sichtbarkeit',
		visibleToAll: 'Für alle im Haushalt sichtbar',
		visibleFor: 'Sichtbar für:',
		balance: 'Saldo',
		shops: {
			title: 'Shops und Zahlungsdienste',
			hint: 'Zeigen, was hinter „Amazon“ oder „PayPal“ auf dem Kontoauszug steckt.',
			noFile: 'Noch keine Datei',
			count: {
				amazon: { one: '{count} Bestellung', other: '{count} Bestellungen' },
				paypal: { one: '{count} Zahlung', other: '{count} Zahlungen' }
			},
			lastImport: 'zuletzt importiert am {when}',
			toReview: '{count} zu prüfen',
			uploadFor: 'Datei für {name} hochladen',
			more: 'Weitere Aktionen für {name}',
			editTitle: '{name} bearbeiten',
			deleteTitle: 'Händlerkonto löschen'
		},
		templates: {
			title: 'CSV-Vorlagen',
			intro: 'Gespeicherte Spaltenzuordnungen für CSV-Dateien, die Budgie nicht von selbst erkennt.',
			empty:
				'Noch keine eigenen Vorlagen. Eine Vorlage entsteht, wenn du beim Import einer unbekannten CSV-Datei die Spalten zuordnest und „Als Vorlage speichern“ wählst.',
			created: 'angelegt {when}',
			confirmDelete: 'Vorlage „{name}“ löschen?',
			delete: 'Vorlage {name} löschen'
		},
		detail: {
			general: 'Allgemein',
			deleteTitle: 'Konto löschen',
			deleteText: {
				one: 'Löscht das Konto und seine {count} Buchung. Solange der Bankzugang besteht, legt ein Abruf das Konto neu an.',
				other: 'Löscht das Konto und seine {count} Buchungen. Solange der Bankzugang besteht, legt ein Abruf das Konto neu an.'
			},
			deleteTextCash: {
				one: 'Löscht das Konto und seine {count} Buchung.',
				other: 'Löscht das Konto und seine {count} Buchungen.'
			},
			deleteButton: 'Konto löschen',
			deleteConfirm: 'Wirklich endgültig löschen?',
			deleteYes: 'Ja, löschen',
			lastSync: 'Letzter Abruf',
			stats: 'Überblick',
			viewTransactions: 'Buchungen dieses Kontos ansehen →',
			bankAccess: 'Bankzugang',
			otherAccounts: {
				zero: 'Kein weiteres Konto nutzt diesen Zugang',
				one: '{count} weiteres Konto nutzt diesen Zugang',
				other: '{count} weitere Konten nutzen diesen Zugang'
			},
			autoSync: 'Automatischer Abruf {every}',
			autoSyncOff: 'Automatischer Abruf aus',
			manage: 'Zugang unter Konten verwalten →',
			notFound: 'Dieses Konto gibt es nicht (mehr).'
		}
	},
	errors: {
		validation: {
			missing: 'Pflichtfeld fehlt: {field}',
			tooShort: '{field}: mindestens {min} Zeichen',
			tooLong: '{field}: höchstens {max} Zeichen',
			pattern: '{field}: ungültige Zeichen'
		},
		http: 'Fehler {status}'
	},
	ui: {
		date: {
			label: 'Datum',
			placeholder: 'Datum wählen',
			prevMonth: 'Vormonat',
			nextMonth: 'Nächster Monat',
			today: 'Heute',
			clear: 'Leeren'
		},
		month: {
			label: 'Monat',
			placeholder: 'Monat wählen',
			all: 'Alle Monate',
			prevYear: 'Vorjahr',
			nextYear: 'Nächstes Jahr',
			thisMonth: 'Dieser Monat'
		},
		number: {
			less: 'Weniger',
			more: 'Mehr'
		},
		password: {
			show: 'Passwort anzeigen',
			hide: 'Passwort verbergen'
		},
		select: {
			placeholder: 'Bitte wählen',
			search: 'Suchen',
			searchPlaceholder: 'Suchen …',
			noResults: 'Nichts gefunden'
		}
	}
};

export type Messages = Widen<typeof de>;
export default de;

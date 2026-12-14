/* PadRunner languages: follows the phone's language (Spanish, French, English), or the choice in More → Language.
   Works by swapping on-screen English for the chosen language as it appears, so anything not listed simply stays English. */
(function () {
  'use strict';
  const KEY = 'pr.lang';
  let pref = 'auto';
  try { pref = localStorage.getItem(KEY) || 'auto'; } catch (e) { /* private mode */ }
  const sys = ((navigator.languages && navigator.languages[0]) || navigator.language || 'en').toLowerCase();
  const L = pref !== 'auto' ? pref : sys.startsWith('es') ? 'es' : sys.startsWith('fr') ? 'fr' : 'en';
  document.documentElement.lang = L;

  // English → [Español, Français]
  const D = {
    // tabs, header, map
    'Map': ['Mapa', 'Carte'], 'History': ['Historial', 'Historique'], 'Drives': ['Viajes', 'Trajets'],
    'Saved': ['Guardados', 'Enregistrés'], 'More': ['Más', 'Plus'], 'Settings': ['Ajustes', 'Réglages'],
    'Search API, lease, operator…': ['Buscar API, arrendamiento, operador…', 'Rechercher API, concession, exploitant…'],
    'Filters': ['Filtros', 'Filtres'], 'Map type': ['Tipo de mapa', 'Type de carte'], 'My location': ['Mi ubicación', 'Ma position'],
    'Zoom in': ['Acercar', 'Zoom avant'], 'Zoom out': ['Alejar', 'Zoom arrière'],
    'Lease road for the selected well': ['Camino de acceso del pozo seleccionado', "Chemin d'accès du puits sélectionné"],
    'Tap a well first, then tap this to set its lease road': ['Toque un pozo primero y luego esto para marcar su camino de acceso', "Touchez d'abord un puits, puis ceci pour tracer son chemin d'accès"],
    'Satellite + roads': ['Satélite + calles', 'Satellite + routes'], 'Satellite only': ['Solo satélite', 'Satellite seulement'], 'Road map': ['Mapa de calles', 'Plan routier'],
    'Satellite / labels': ['Satélite / etiquetas', 'Satellite / étiquettes'],
    'Collapse or expand': ['Contraer o expandir', 'Réduire ou agrandir'],
    'Google Maps failed to load': ['No se pudo cargar Google Maps', 'Google Maps n’a pas pu se charger'],
    'Could not load well data': ['No se pudieron cargar los pozos', 'Impossible de charger les puits'], '(offline)': ['(sin conexión)', '(hors ligne)'],
    'No wells found for that name': ['No se encontraron pozos con ese nombre', 'Aucun puits trouvé pour ce nom'],
    'No matching wells.': ['No hay pozos que coincidan.', 'Aucun puits correspondant.'],
    'No matches with your current filters.': ['No hay resultados con sus filtros actuales.', 'Aucun résultat avec vos filtres actuels.'],
    'Close matches': ['Resultados parecidos', 'Résultats proches'], 'All leases': ['Todos los arrendamientos', 'Toutes les concessions'],
    'tap the one you want': ['toque el que quiera', 'touchez celui que vous voulez'],
    'Tip: tap the legend on the map to show or hide a type.': ['Consejo: toque la leyenda del mapa para mostrar u ocultar un tipo.', 'Astuce : touchez la légende de la carte pour afficher ou masquer un type.'],
    'Unnamed lease': ['Arrendamiento sin nombre', 'Concession sans nom'],
    // well types / legend
    'Well': ['Pozo', 'Puits'], 'Wells': ['Pozos', 'Puits'], 'SWD': ['SWD', 'SWD'], 'Orphan': ['Huérfano', 'Orphelin'], 'ORPHAN': ['HUÉRFANO', 'ORPHELIN'],
    'Water': ['Agua', 'Eau'], 'Other': ['Otro', 'Autre'], 'Plugged': ['Taponado', 'Bouché'],
    'SWD / injection': ['SWD / inyección', 'SWD / injection'], 'Salt water disposal': ['Disposición de agua salada', 'Élimination d’eau salée'],
    'Orphan well': ['Pozo huérfano', 'Puits orphelin'], 'Oil': ['Petróleo', 'Pétrole'], 'Gas': ['Gas', 'Gaz'], 'Oil & gas': ['Petróleo y gas', 'Pétrole et gaz'],
    'Injection': ['Inyección', 'Injection'], 'Storage': ['Almacenamiento', 'Stockage'], 'Service': ['Servicio', 'Service'], 'Water supply': ['Suministro de agua', 'Approvisionnement en eau'],
    'Test well': ['Pozo de prueba', "Puits d'essai"], 'Dry hole': ['Pozo seco', 'Puits sec'], 'Plugged / dry hole': ['Taponado / pozo seco', 'Bouché / puits sec'],
    'Shut-in': ['Cerrado', 'Fermé'], 'Inactive': ['Inactivo', 'Inactif'], 'Active': ['Activo', 'Actif'], 'Temporarily abandoned': ['Abandonado temporalmente', 'Abandonné temporairement'],
    'Permitted (not drilled yet)': ['Con permiso (aún sin perforar)', 'Autorisé (pas encore foré)'], 'Drilling / being completed': ['Perforando / en terminación', 'En forage / en complétion'],
    'Confidential (new well)': ['Confidencial (pozo nuevo)', 'Confidentiel (nouveau puits)'], 'Cathodic': ['Catódico', 'Cathodique'],
    'Orphan well: operator has been delinquent with the RRC for 12+ months. May be unmaintained; use caution on location.': ['Pozo huérfano: el operador lleva más de 12 meses moroso con la RRC. Puede estar sin mantenimiento; tenga cuidado en la locación.', "Puits orphelin : l'exploitant est en défaut auprès de la RRC depuis plus de 12 mois. Possiblement non entretenu ; prudence sur le site."],
    // well card
    '➤ Navigate': ['➤ Navegar', '➤ Naviguer'], 'Navigate': ['Navegar', 'Naviguer'], 'Save': ['Guardar', 'Enregistrer'],
    'Arrive by': ['Llegar a las', 'Arriver à'], 'Leaving from': ['Saliendo de', 'Départ de'], 'Leave by': ['Salir a las', 'Partir à'],
    'Should have left': ['Debió salir', 'Vous deviez partir'], 'away': ['de camino', 'de trajet'], 'today': ['hoy', "aujourd'hui"], 'tomorrow': ['mañana', 'demain'],
    'Today': ['Hoy', "Aujourd'hui"], 'Yesterday': ['Ayer', 'Hier'], 'yesterday': ['ayer', 'hier'], 'just now': ['ahora mismo', "à l'instant"],
    'Set alarm': ['Poner alarma', "Régler l'alarme"], 'Add to calendar': ['Agregar al calendario', "Ajouter à l'agenda"],
    'Figuring drive time…': ['Calculando tiempo de manejo…', 'Calcul du temps de trajet…'], 'Finding where you are…': ['Buscando su ubicación…', 'Recherche de votre position…'],
    'Turn on location or pick a saved spot': ['Active la ubicación o elija un lugar guardado', 'Activez la localisation ou choisissez un lieu enregistré'],
    'Add note': ['Agregar nota', 'Ajouter une note'], 'Edit note': ['Editar nota', 'Modifier la note'], 'Share': ['Compartir', 'Partager'],
    'Well info': ['Información del pozo', 'Infos du puits'], 'Notes': ['Notas', 'Notes'],
    'API': ['API', 'API'], 'Operator': ['Operador', 'Exploitant'], 'County': ['Condado', 'Comté'], 'Field': ['Campo', 'Champ'], 'Lease road': ['Camino de acceso', "Chemin d'accès"],
    'Permit #': ['Permiso #', 'Permis no'], 'Permit issued': ['Permiso emitido', 'Permis délivré'], 'Spud': ['Inicio de perforación', 'Début du forage'],
    'Surface (GPS)': ['Superficie (GPS)', 'Surface (GPS)'], 'Survey': ['Levantamiento', 'Arpentage'], 'Total depth': ['Profundidad total', 'Profondeur totale'],
    'Well type': ['Tipo de pozo', 'Type de puits'], 'Status': ['Estado', 'Statut'], 'RRC district': ['Distrito RRC', 'District RRC'], 'Horizontal only': ['Solo horizontales', 'Horizontaux seulement'],
    'Well #': ['Pozo #', 'Puits no'], 'Show on map': ['Ver en el mapa', 'Voir sur la carte'], 'Remove': ['Quitar', 'Retirer'], 'Copied': ['Copiado', 'Copié'],
    'Share your note too?': ['¿Compartir también su nota?', 'Partager aussi votre note ?'], 'Share without': ['Compartir sin nota', 'Partager sans la note'],
    'Your note on this well:': ['Su nota sobre este pozo:', 'Votre note sur ce puits :'], 'Note for': ['Nota para', 'Note pour'],
    'Notes: gate code, which turn, road condition…': ['Notas: código de la puerta, qué vuelta, estado del camino…', 'Notes : code de barrière, quel virage, état de la route…'],
    'Gate code, what to bring, who to call…': ['Código de la puerta, qué llevar, a quién llamar…', 'Code de barrière, quoi apporter, qui appeler…'],
    "You've arrived": ['Ha llegado', 'Vous êtes arrivé'], 'Navigation could not start': ['No se pudo iniciar la navegación', 'La navigation n’a pas pu démarrer'],
    'On location': ['En la locación', 'Sur le site'], 'On location:': ['En la locación:', 'Sur le site :'], 'Logged visit:': ['Visita registrada:', 'Visite enregistrée :'], 'Logged visit': ['Visita registrada', 'Visite enregistrée'],
    // lease road tools
    'Set point': ['Marcar punto', 'Placer un point'], 'Finish': ['Terminar', 'Terminer'], 'Undo': ['Deshacer', 'Annuler'], 'Cancel': ['Cancelar', 'Annuler'],
    'Move the map to the next turn first': ['Mueva el mapa a la siguiente vuelta primero', "Déplacez d'abord la carte jusqu'au prochain virage"],
    'Entrance removed · Navigate goes to the pad': ['Entrada eliminada · Navegar lleva a la locación', 'Entrée supprimée · Naviguer mène à la plateforme'],
    'lease road leaves the highway': ['el camino de acceso sale de la carretera', "le chemin d'accès quitte la route"],
    // drives
    'Drive log': ['Registro de viajes', 'Journal de trajets'], 'Wake-up alarm': ['Alarma para despertar', 'Réveil'], 'Wake me up before I leave': ['Despiértame antes de salir', 'Réveillez-moi avant de partir'],
    'Off': ['No', 'Non'], 'Head home to…': ['Ir a casa a…', 'Rentrer à…'], '＋ Add a spot…': ['＋ Agregar un lugar…', '＋ Ajouter un lieu…'], '+ Missed drive': ['+ Viaje olvidado', '+ Trajet oublié'], 'Report / export': ['Reporte / exportar', 'Rapport / exporter'],
    'Trips log automatically when you tap Navigate. Tap an entry to edit miles or see details.': ['Los viajes se registran solos al tocar Navegar. Toque uno para editar las millas o ver detalles.', 'Les trajets s’enregistrent quand vous touchez Naviguer. Touchez-en un pour modifier les milles ou voir les détails.'],
    'Add fuel receipt': ['Agregar recibo de gasolina', 'Ajouter un reçu de carburant'], 'This month': ['Este mes', 'Ce mois-ci'], 'This week': ['Esta semana', 'Cette semaine'],
    'Last week': ['La semana pasada', 'La semaine dernière'], 'Last month': ['El mes pasado', 'Le mois dernier'], 'This year': ['Este año', 'Cette année'], 'Last year': ['El año pasado', "L'an dernier"],
    'To wellsite': ['Al pozo', "Jusqu'au puits"], 'Return': ['Regreso', 'Retour'], 'mi': ['mi', 'mi'], 'gal': ['gal', 'gal'], 'trip': ['viaje', 'trajet'], 'Trips': ['Viajes', 'Trajets'],
    'No drives yet this month.': ['Aún no hay viajes este mes.', 'Aucun trajet ce mois-ci.'], 'No drives in this period.': ['No hay viajes en este periodo.', 'Aucun trajet pour cette période.'],
    'Add missed drive': ['Agregar viaje olvidado', 'Ajouter un trajet oublié'], 'Wellsite / destination': ['Pozo / destino', 'Puits / destination'], 'Wellsite': ['Pozo', 'Puits'],
    'Lease and well #, or a place': ['Arrendamiento y pozo #, o un lugar', 'Concession et no de puits, ou un lieu'], 'Date': ['Fecha', 'Date'], 'From': ['Desde', 'De'], 'To': ['Hasta', 'À'],
    'To wellsite (mi)': ['Al pozo (mi)', "Jusqu'au puits (mi)"], 'Return (mi)': ['Regreso (mi)', 'Retour (mi)'], 'Out (mi)': ['Ida (mi)', 'Aller (mi)'], 'Total (mi)': ['Total (mi)', 'Total (mi)'],
    'Return = same as to wellsite': ['Regreso = igual que la ida', 'Retour = identique à l’aller'], 'Purpose': ['Propósito', 'Motif'], 'Work': ['Trabajo', 'Travail'], 'Personal': ['Personal', 'Personnel'],
    'Business': ['Negocio', 'Affaires'], 'Notes / business purpose': ['Notas / propósito de negocio', "Notes / motif d'affaires"], 'e.g. Cleanout, ticket #': ['ej. Limpieza, ticket #', 'ex. Nettoyage, billet no'],
    'Enter miles': ['Ingresar millas', 'Entrer les milles'], 'Enter the miles to the wellsite': ['Ingrese las millas al pozo', "Entrez les milles jusqu'au puits"],
    'Delete': ['Eliminar', 'Supprimer'], 'Delete entry': ['Eliminar registro', "Supprimer l'entrée"], 'Delete this entry?': ['¿Eliminar este registro?', 'Supprimer cette entrée ?'], 'Entry deleted': ['Registro eliminado', 'Entrée supprimée'],
    'Remove receipt': ['Quitar recibo', 'Retirer le reçu'], 'Receipt added, enter the total': ['Recibo agregado, ingrese el total', 'Reçu ajouté, entrez le total'], 'Photo not found on this phone': ['La foto no está en este teléfono', 'Photo introuvable sur ce téléphone'],
    'Log this drive for taxes?': ['¿Registrar este viaje para impuestos?', 'Enregistrer ce trajet pour les impôts ?'], 'Log round trip': ['Registrar ida y vuelta', 'Enregistrer aller-retour'], 'Log one way': ['Registrar solo ida', 'Enregistrer aller simple'], "Don't log": ['No registrar', 'Ne pas enregistrer'],
    'Adds this trip to your drive log using the route miles to the well. You can edit the miles and add fuel receipts under Drives.': ['Agrega este viaje a su registro con las millas de la ruta al pozo. Puede editar las millas y agregar recibos de gasolina en Viajes.', 'Ajoute ce trajet à votre journal avec les milles de la route jusqu’au puits. Vous pouvez modifier les milles et ajouter des reçus dans Trajets.'],
    'Already in your drive log': ['Ya está en su registro de viajes', 'Déjà dans votre journal'], 'Round trip': ['Ida y vuelta', 'Aller-retour'], 'One way': ['Solo ida', 'Aller simple'],
    'To the well and back': ['Al pozo y de regreso', 'Au puits et retour'], 'To the well only': ['Solo al pozo', 'Au puits seulement'], 'When I navigate to a well': ['Cuando navego a un pozo', 'Quand je navigue vers un puits'], 'Ask me': ['Preguntarme', 'Me demander'],
    "Couldn't get your location. Enter the miles under Drives": ['No se pudo obtener su ubicación. Ingrese las millas en Viajes', 'Position introuvable. Entrez les milles dans Trajets'], "Couldn't get your location": ['No se pudo obtener su ubicación', 'Position introuvable'],
    'Spreadsheet (.csv)': ['Hoja de cálculo (.csv)', 'Tableur (.csv)'], 'Report with receipts (PDF / print)': ['Reporte con recibos (PDF / imprimir)', 'Rapport avec reçus (PDF / imprimer)'], 'Receipt photos only': ['Solo fotos de recibos', 'Photos des reçus seulement'],
    'Export': ['Exportar', 'Exporter'], 'Building report…': ['Creando reporte…', 'Création du rapport…'], 'Could not share the file': ['No se pudo compartir el archivo', 'Impossible de partager le fichier'],
    'Could not open the print dialog': ['No se pudo abrir la impresión', "Impossible d'ouvrir l'impression"], 'Allow pop-ups to open the report': ['Permita ventanas emergentes para abrir el reporte', 'Autorisez les fenêtres pour ouvrir le rapport'],
    'Saved to Downloads': ['Guardado en Descargas', 'Enregistré dans Téléchargements'], 'Download not allowed here': ['No se permite descargar aquí', 'Téléchargement non autorisé ici'], 'Copy not allowed here': ['No se permite copiar aquí', 'Copie non autorisée ici'],
    'Day': ['Día', 'Jour'], 'Any time': ['Cualquier momento', "N'importe quand"], 'work miles': ['millas de trabajo', 'milles de travail'], 'other miles': ['otras millas', 'autres milles'], 'mileage value': ['valor del millaje', 'valeur du kilométrage'],
    // report document
    'Mileage Log': ['Registro de millaje', 'Journal de kilométrage'], 'Vehicle Mileage & Fuel Log': ['Registro de millaje y gasolina del vehículo', 'Journal de kilométrage et de carburant'], 'Vehicle Mileage &amp; Fuel Log': ['Registro de millaje y gasolina del vehículo', 'Journal de kilométrage et de carburant'],
    'Period:': ['Periodo:', 'Période :'], 'Driver:': ['Conductor:', 'Conducteur :'], 'Vehicle:': ['Vehículo:', 'Véhicule :'], 'Rate:': ['Tarifa:', 'Taux :'],
    'Business miles': ['Millas de negocio', "Milles d'affaires"], 'Mileage amount': ['Monto por millaje', 'Montant du kilométrage'], 'Start': ['Inicio', 'Départ'], 'Fuel': ['Gasolina', 'Carburant'], 'Totals': ['Totales', 'Totaux'],
    'Employee signature / date': ['Firma del empleado / fecha', "Signature de l'employé / date"], 'Approved by / date': ['Aprobado por / fecha', 'Approuvé par / date'], 'Fuel receipts': ['Recibos de gasolina', 'Reçus de carburant'],
    'No drives in this period': ['No hay viajes en este periodo', 'Aucun trajet pour cette période'], 'Save as PDF / Print': ['Guardar PDF / Imprimir', 'Enregistrer en PDF / Imprimer'], 'Close': ['Cerrar', 'Fermer'],
    // history / saved
    'Wells you\'ve navigated to or arrived at. Arrivals log automatically when you get to a well while the app is open.': ['Pozos a los que navegó o llegó. Las llegadas se registran solas cuando llega a un pozo con la app abierta.', "Puits vers lesquels vous avez navigué ou où vous êtes arrivé. Les arrivées s'enregistrent quand l'app est ouverte."],
    "Wells you've navigated to or arrived at. Arrivals log automatically when you get to a well while the app is open.": ['Pozos a los que navegó o llegó. Las llegadas se registran solas cuando llega a un pozo con la app abierta.', "Puits vers lesquels vous avez navigué ou où vous êtes arrivé. Les arrivées s'enregistrent quand l'app est ouverte."],
    '30 days': ['30 días', '30 jours'], '90 days': ['90 días', '90 jours'], '1 year': ['1 año', '1 an'], 'All': ['Todo', 'Tout'], 'Navigated': ['Navegado', 'Navigué'],
    'No visits yet. Wells you navigate to or check in at show up here.': ['Aún no hay visitas. Aquí aparecen los pozos a los que navega o donde se registra.', 'Aucune visite. Les puits vers lesquels vous naviguez apparaissent ici.'],
    'Clear history': ['Borrar historial', "Effacer l'historique"], 'Clear visit history?': ['¿Borrar el historial de visitas?', "Effacer l'historique des visites ?"], 'History cleared': ['Historial borrado', 'Historique effacé'],
    'Tap the star on a well to keep it here.': ['Toque la estrella de un pozo para guardarlo aquí.', "Touchez l'étoile d'un puits pour le garder ici."],
    'My pins': ['Mis pines', 'Mes repères'], 'No pins yet.': ['Aún no hay pines.', 'Aucun repère.'], 'New pin': ['Pin nuevo', 'Nouveau repère'], 'Edit pin': ['Editar pin', 'Modifier le repère'], 'Pin saved': ['Pin guardado', 'Repère enregistré'],
    'Name (e.g. Gate off FM 1213)': ['Nombre (ej. Puerta en FM 1213)', 'Nom (ex. Barrière sur FM 1213)'], 'Tap to center map · long-press map to pin': ['Toque para centrar · mantenga presionado el mapa para poner un pin', 'Touchez pour centrer · appui long pour un repère'],
    'Drop pins for turn-offs, gates, cattle guards and pad entrances: long-press the map, or use the pin button to drop one where you\'re standing.': ['Ponga pines en desvíos, puertas, guardaganados y entradas de locación: mantenga presionado el mapa o use el botón de pin donde está parado.', 'Placez des repères aux embranchements, barrières, passages canadiens et entrées : appui long sur la carte ou bouton repère là où vous êtes.'],
    "Drop pins for turn-offs, gates, cattle guards and pad entrances: long-press the map, or use the pin button to drop one where you're standing.": ['Ponga pines en desvíos, puertas, guardaganados y entradas de locación: mantenga presionado el mapa o use el botón de pin donde está parado.', 'Placez des repères aux embranchements, barrières, passages canadiens et entrées : appui long sur la carte ou bouton repère là où vous êtes.'],
    // settings
    'My states': ['Mis estados', 'Mes États'], 'Data': ['Datos', 'Données'], 'Backup': ['Respaldo', 'Sauvegarde'], 'Leave-from spots': ['Lugares de salida', 'Lieux de départ'],
    'Profile': ['Perfil', 'Profil'], 'Navigation app': ['App de navegación', 'App de navigation'], 'Developer': ['Desarrollador', 'Développeur'], 'Language': ['Idioma', 'Langue'],
    'Wells load only for the states you pick, which keeps the map quick. New wells update automatically.': ['Los pozos se cargan solo para los estados que elija, así el mapa va rápido. Los pozos nuevos se actualizan solos.', 'Les puits ne se chargent que pour les États choisis, pour une carte rapide. Les nouveaux puits se mettent à jour seuls.'],
    'All states': ['Todos los estados', 'Tous les États'], 'states': ['estados', 'États'], 'Keep at least one state': ['Deje al menos un estado', 'Gardez au moins un État'], 'Pick at least one state': ['Elija al menos un estado', 'Choisissez au moins un État'],
    'coming soon': ['próximamente', 'bientôt'], 'Turn on': ['Activar', 'Activer'], 'Not now': ['Ahora no', 'Pas maintenant'],
    "Wells come from each state's and province's official regulator and are checked for new permits every night. Locations come from the permit plat; always confirm on the satellite view.": ['Los pozos vienen del regulador oficial de cada estado y provincia, y se revisan cada noche en busca de permisos nuevos. La ubicación viene del plano del permiso; confírmela siempre en la vista satelital.', "Les puits proviennent de l'organisme de réglementation de chaque État et province et sont vérifiés chaque nuit. L'emplacement vient du plan du permis ; confirmez toujours sur la vue satellite."],
    'Check for new data': ['Buscar datos nuevos', 'Vérifier les nouvelles données'], 'Loading sources…': ['Cargando fuentes…', 'Chargement des sources…'], 'Loading…': ['Cargando…', 'Chargement…'],
    'Saved wells, notes and pins live on this phone only. Export to keep a copy or move them to another phone.': ['Los pozos guardados, notas y pines viven solo en este teléfono. Exporte para guardar una copia o pasarlos a otro teléfono.', 'Les puits enregistrés, notes et repères restent sur ce téléphone. Exportez pour en garder une copie ou les transférer.'],
    'Import': ['Importar', 'Importer'], 'Backup imported': ['Respaldo importado', 'Sauvegarde importée'], 'That file is not a PadRunner backup': ['Ese archivo no es un respaldo de PadRunner', "Ce fichier n'est pas une sauvegarde PadRunner"], 'Export or import': ['Exportar o importar', 'Exporter ou importer'],
    'None yet. Add your home or man camp to plan drives from there.': ['Ninguno aún. Agregue su casa o campamento para planear viajes desde ahí.', 'Aucun. Ajoutez votre maison ou camp pour planifier vos trajets.'], 'None yet': ['Ninguno aún', 'Aucun'],
    '＋ Add a spot': ['＋ Agregar lugar', '＋ Ajouter un lieu'], '＋ Add a spot…': ['＋ Agregar lugar…', '＋ Ajouter un lieu…'], 'Add a leave-from spot': ['Agregar lugar de salida', 'Ajouter un lieu de départ'],
    'Name': ['Nombre', 'Nom'], 'Address or coordinates': ['Dirección o coordenadas', 'Adresse ou coordonnées'], '123 Main St, Midland TX — or 31.99, -102.08': ['123 Main St, Midland TX — o 31.99, -102.08', '123 Main St, Midland TX — ou 31.99, -102.08'],
    'Man camp, Home, Yard…': ['Campamento, Casa, Yarda…', 'Camp, Maison, Cour…'], 'House, man camp, yard': ['Casa, campamento, yarda', 'Maison, camp, cour'],
    'Home, man camp, the yard… Pick one under “Leaving from” on any well to see when to head out.': ['Casa, campamento, la yarda… Elija uno en “Saliendo de” en cualquier pozo para ver a qué hora salir.', 'Maison, camp, la cour… Choisissez-en un sous « Départ de » sur un puits pour savoir quand partir.'],
    'Using your current location': ['Usando su ubicación actual', 'Position actuelle utilisée'], 'Looking up…': ['Buscando…', 'Recherche…'], 'Type an address, or tap “Use where I am right now”.': ['Escriba una dirección o toque “Usar donde estoy ahora”.', 'Tapez une adresse ou touchez « Utiliser ma position ».'],
    'Location not available': ['Ubicación no disponible', 'Position non disponible'], 'Your name': ['Su nombre', 'Votre nom'], 'Company / LLC': ['Compañía / LLC', 'Entreprise'], 'Your LLC': ['Su LLC', 'Votre entreprise'], 'Vehicle': ['Vehículo', 'Véhicule'],
    'Shown on your drive log and exports.': ['Aparece en su registro de viajes y exportaciones.', 'Affiché sur votre journal et vos exports.'], 'Not set': ['Sin definir', 'Non défini'],
    'IRS rate': ['Tarifa del IRS', 'Taux IRS'], 'Custom rate (¢/mile)': ['Tarifa propia (¢/milla)', 'Taux perso (¢/mille)'],
    "IRS standard business rate is applied by drive date (2026: 72.5¢ Jan–Jun, 76¢ from Jul 1). Set your own rate to override, e.g. your company's reimbursement rate.": ['La tarifa estándar del IRS se aplica según la fecha (2026: 72.5¢ ene–jun, 76¢ desde el 1 de jul). Ponga su propia tarifa para reemplazarla, ej. la de reembolso de su compañía.', "Le taux standard de l'IRS s'applique selon la date (2026 : 72,5¢ jan–juin, 76¢ dès le 1er juil). Indiquez votre propre taux, ex. celui de votre entreprise."],
    'Log a visit automatically when I arrive at a well': ['Registrar una visita al llegar a un pozo', 'Enregistrer une visite à mon arrivée au puits'],
    'Privacy policy': ['Política de privacidad', 'Politique de confidentialité'], 'Terms of service': ['Términos de servicio', "Conditions d'utilisation"],
    'PadRunner · find the pad, log the miles': ['PadRunner · encuentre la locación, registre las millas', 'PadRunner · trouvez le site, notez les milles'],
    'Automatic (phone language)': ['Automático (idioma del teléfono)', 'Automatique (langue du téléphone)'],
    'Test the new-user experience. Replay welcome keeps your saved wells and drive log.': ['Pruebe la experiencia de usuario nuevo. Repetir bienvenida conserva sus pozos y viajes.', "Testez l'expérience nouvel utilisateur. Revoir l'accueil garde vos puits et trajets."],
    'Replay welcome': ['Repetir bienvenida', "Revoir l'accueil"], 'Reset': ['Restablecer', 'Réinitialiser'], 'Real GPS': ['GPS real', 'GPS réel'], 'Hide developer tools': ['Ocultar herramientas', 'Masquer les outils'],
    // welcome / states
    'Welcome to PadRunner 👋': ['Bienvenido a PadRunner 👋', 'Bienvenue dans PadRunner 👋'],
    'You can add states anytime in More → My states. Your states update with new wells automatically.': ['Puede agregar estados cuando quiera en Más → Mis estados. Sus estados se actualizan con pozos nuevos.', 'Ajoutez des États quand vous voulez dans Plus → Mes États. Ils se mettent à jour automatiquement.'],
    'Your choice is remembered. "Not now" asks again in a week. Change it in More.': ['Se recuerda su elección. "Ahora no" vuelve a preguntar en una semana. Cámbielo en Más.', 'Votre choix est mémorisé. « Pas maintenant » redemande dans une semaine. Modifiable dans Plus.'],
    'Show them': ['Mostrarlos', 'Les afficher'], 'Show': ['Mostrar', 'Afficher'], 'Dismiss': ['Descartar', 'Ignorer'],
    // teams
    'PadRunner Teams': ['PadRunner Equipos', 'PadRunner Équipes'], 'Sign in': ['Iniciar sesión', 'Se connecter'], 'Sign out': ['Cerrar sesión', 'Se déconnecter'], 'Create account': ['Crear cuenta', 'Créer un compte'],
    'Email': ['Correo', 'Courriel'], 'Password': ['Contraseña', 'Mot de passe'], 'Forgot password?': ['¿Olvidó su contraseña?', 'Mot de passe oublié ?'],
    // misc
    'Edit': ['Editar', 'Modifier'], 'Done': ['Listo', 'Terminé'], 'Clear': ['Borrar', 'Effacer'], 'Location': ['Ubicación', 'Position'], 'Name the spot': ['Nombre del lugar', 'Nom du lieu'],
    'Google Maps': ['Google Maps', 'Google Maps'], 'Waze': ['Waze', 'Waze'], 'Apple Maps': ['Apple Maps', 'Plans d’Apple'], 'PadRunner': ['PadRunner', 'PadRunner'],
    'Drive report': ['Reporte de viajes', 'Rapport de trajets'], 'wells': ['pozos', 'puits'], 'Oil & Gas': ['Petróleo y gas', 'Pétrole et gaz'],
    'Map needs a Google Maps key': ['El mapa necesita una clave de Google Maps', 'La carte nécessite une clé Google Maps'], 'Add your key in': ['Agregue su clave en', 'Ajoutez votre clé dans'],
    'Something went wrong': ['Algo salió mal', 'Un problème est survenu'], 'Using real GPS': ['Usando GPS real', 'GPS réel utilisé'],
    // states / provinces
    'Texas': ['Texas', 'Texas'], 'New Mexico': ['Nuevo México', 'Nouveau-Mexique'], 'Oklahoma': ['Oklahoma', 'Oklahoma'], 'Louisiana': ['Luisiana', 'Louisiane'],
    'North Dakota': ['Dakota del Norte', 'Dakota du Nord'], 'South Dakota': ['Dakota del Sur', 'Dakota du Sud'], 'Montana': ['Montana', 'Montana'], 'California': ['California', 'Californie'],
    'Pennsylvania': ['Pensilvania', 'Pennsylvanie'], 'West Virginia': ['Virginia Occidental', 'Virginie-Occidentale'], 'Ohio': ['Ohio', 'Ohio'], 'Kansas': ['Kansas', 'Kansas'],
    'Utah': ['Utah', 'Utah'], 'Alaska': ['Alaska', 'Alaska'], 'Illinois': ['Illinois', 'Illinois'], 'Kentucky': ['Kentucky', 'Kentucky'], 'Michigan': ['Míchigan', 'Michigan'],
    'New York': ['Nueva York', 'New York'], 'Florida': ['Florida', 'Floride'], 'Wyoming': ['Wyoming', 'Wyoming'], 'Colorado': ['Colorado', 'Colorado'],
    'Alberta': ['Alberta', 'Alberta'], 'British Columbia': ['Columbia Británica', 'Colombie-Britannique'], 'Saskatchewan': ['Saskatchewan', 'Saskatchewan'], 'Manitoba': ['Manitoba', 'Manitoba'],
  };

  // Text with numbers or names in it
  const P = [
    [/^(\d+) days ago$/, ['hace $1 días', 'il y a $1 jours']], [/^(\d+) d ago$/, ['hace $1 d', 'il y a $1 j']], [/^(\d+) h ago$/, ['hace $1 h', 'il y a $1 h']],
    [/^(\d+) mo ago$/, ['hace $1 meses', 'il y a $1 mois']],
    [/^(\d[\d,]*) wells?$/, ['$1 pozos', '$1 puits']], [/^(\d+) active$/, ['$1 activos', '$1 actifs']], [/^(\d+) states$/, ['$1 estados', '$1 États']],
    [/^(\d+) sources · newest (.+)$/, ['$1 fuentes · la más reciente $2', '$1 sources · la plus récente $2']],
    [/^(.+) · updated (.+) ago$/, ['$1 · actualizado hace $2', '$1 · mis à jour il y a $2']], [/^(.+) updated (.+)$/, ['$1 actualizado $2', '$1 mis à jour $2']],
    [/^(\d+) more leases? · keep typing$/, ['$1 arrendamientos más · siga escribiendo', '$1 concessions de plus · continuez à taper']],
    [/^Mileage · (.+) IRS rate$/, ['Millaje · tarifa del IRS $1', 'Kilométrage · taux IRS $1']], [/^Mileage · (.+)$/, ['Millaje · $1', 'Kilométrage · $1']],
    [/^[Ff]uel · (\d+) receipts?$/, ['Gasolina · $1 recibos', 'Carburant · $1 reçus']],
    [/^(\d{4}) MILEAGE \/ FUEL$/, ['MILLAJE / GASOLINA $1', 'KILOMÉTRAGE / CARBURANT $1']], [/^(\d{4}) [Mm]ileage \/ [Ff]uel$/, ['Millaje / gasolina $1', 'Kilométrage / carburant $1']],
    [/^(\d{4}) WORK$/, ['TRABAJO $1', 'TRAVAIL $1']], [/^(\d{4}) [Ww]ork$/, ['Trabajo $1', 'Travail $1']],
    [/^Loading wells for (.+)$/, ['Cargando pozos de $1', 'Chargement des puits : $1']], [/^(.+) wells on$/, ['Pozos de $1 activados', 'Puits activés : $1']],
    [/^Saved “(.+)”$/, ['Guardado “$1”', 'Enregistré « $1 »']], [/^Added ([\d.]+) mi$/, ['Agregadas $1 mi', '$1 mi ajoutés']],
    [/^Navigation could not start \((.+)\)$/, ['No se pudo iniciar la navegación ($1)', 'La navigation n’a pas pu démarrer ($1)']],
    [/^On location: (.+)$/, ['En la locación: $1', 'Sur le site : $1']], [/^Logged visit: (.+)$/, ['Visita registrada: $1', 'Visite enregistrée : $1']],
    [/^That spot is (\d+) mi from the well\. Move closer\.$/, ['Ese punto está a $1 mi del pozo. Acérquese.', 'Ce point est à $1 mi du puits. Rapprochez-vous.']],
    [/^Showing (.+)$/, ['Mostrando $1', 'Affichage : $1']], [/^Hiding (.+)$/, ['Ocultando $1', 'Masqué : $1']], [/^Pretending: (.+)$/, ['Simulando: $1', 'Simulation : $1']],
    [/^Sent to (.+)$/, ['Enviado a $1', 'Envoyé à $1']], [/^Joined (.+)$/, ['Se unió a $1', 'A rejoint $1']], [/^(.+) ✓$/, ['$1 ✓', '$1 ✓']],
    [/^Leave for (.+)$/, ['Salir hacia $1', 'Partir pour $1']], [/^(\d+) recent permits loaded$/, ['$1 permisos recientes cargados', '$1 permis récents chargés']],
    [/^([\d.]+) mi · est\.$/, ['$1 mi · aprox.', '$1 mi · env.']], [/^To wellsite ([\d.]+) · Return ([\d.]+)$/, ['Al pozo $1 · Regreso $2', 'Aller $1 · Retour $2']],
    [/^([\d.]+) mi ([NSEW]{1,2}) of (.+)$/, ['a $1 mi al $2 de $3', 'à $1 mi au $2 de $3'], d => d.replace(/W/g, 'O')],
    [/^PadRunner v(\d+)$/, ['PadRunner v$1', 'PadRunner v$1']],
    [/^(.+) · (\d+(?:\.\d)?)¢\/mi$/, ['$1 · $2¢/mi', '$1 · $2¢/mi']],
  ];

  const IX = L === 'es' ? 0 : 1;
  const NORM = s => s.replace(/\s+/g, ' ').trim();
  function tr(s) {
    if (L === 'en' || !s) return s;
    const k = NORM(s); if (!k) return s;
    let out = D[k] && D[k][IX];
    if (out == null) {
      for (const [re, v, fix] of P) { if (re.test(k)) { out = k.replace(re, (...g) => v[IX].replace(/\$(\d)/g, (_, i) => fix && i === '2' ? fix(g[2]) : (D[g[i]] ? D[g[i]][IX] : g[i]))); break; } }
      // labels built as "Word · something" / "Word: something"
      if (out == null) { const m = k.match(/^(.+?)( · |: )(.+)$/); if (m && D[m[1]]) out = D[m[1]][IX] + m[2] + (D[m[3]] ? D[m[3]][IX] : m[3]); }
    }
    if (out == null) { const m = k.match(/^([^A-Za-z0-9¿¡"“(]+)\s*(.+)$/); if (m && D[m[2]]) out = m[1] + (m[1].endsWith(' ') ? '' : ' ') + D[m[2]][IX]; }
    if (out == null || out === k) return s;
    const lead = s.match(/^\s*/)[0], trail = s.match(/\s*$/)[0];
    return lead + out + trail;
  }
  window.prLang = L;
  window.prT = tr;
  window.prTrHTML = html => L === 'en' ? html : html.replace(/>([^<>]+)</g, (m, t) => '>' + tr(t) + '<').replace(/<title>([^<]*)<\/title>/, (m, t) => '<title>' + tr(t) + '</title>');
  window.prSetLang = v => { try { localStorage.setItem(KEY, v); } catch (e) { /* ignore */ } location.reload(); };
  window.prLangPref = pref;
  if (L === 'en') return;

  // Swap text as it appears (Google's map draws its own labels in the phone's language, so it's skipped)
  const SKIP = el => el.closest && el.closest('#map, script, style, textarea, [data-noi18n]');
  const ATTRS = ['placeholder', 'title', 'aria-label'];
  function walk(root) {
    if (root.nodeType === 3) { const p = root.parentElement; if (p && !SKIP(p)) { const v = tr(root.nodeValue); if (v !== root.nodeValue) root.nodeValue = v; } return; }
    if (root.nodeType !== 1 || SKIP(root)) return;
    for (const a of ATTRS) if (root.hasAttribute(a)) { const v = tr(root.getAttribute(a)); if (v !== root.getAttribute(a)) root.setAttribute(a, v); }
    const tw = document.createTreeWalker(root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
    let n;
    while ((n = tw.nextNode())) {
      if (n.nodeType === 3) { const p = n.parentElement; if (p && !SKIP(p)) { const v = tr(n.nodeValue); if (v !== n.nodeValue) n.nodeValue = v; } }
      else if (SKIP(n)) { /* skipped subtree's text is filtered by parent check */ }
      else for (const a of ATTRS) if (n.hasAttribute(a)) { const v = tr(n.getAttribute(a)); if (v !== n.getAttribute(a)) n.setAttribute(a, v); }
    }
  }
  const start = () => {
    walk(document.body);
    document.title = tr(document.title);
    new MutationObserver(ms => {
      for (const m of ms) {
        if (m.type === 'childList') m.addedNodes.forEach(walk);
        else if (m.type === 'characterData') walk(m.target);
        else if (m.type === 'attributes') walk(m.target);
      }
    }).observe(document.body, {childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ATTRS});
  };
  if (document.body) start(); else document.addEventListener('DOMContentLoaded', start);
})();

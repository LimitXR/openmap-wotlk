-- Spanish, for the esES and esMX clients.

local _, ns = ...

local locale = GetLocale()
if locale ~= "esES" and locale ~= "esMX" then return end

local L = ns.L
L["Full screen"] = "Pantalla completa"
L["Window"] = "Ventana"
L["Blizzard map"] = "Mapa de Blizzard"
L["Search a zone..."] = "Buscar zona..."
L["city"] = "ciudad"
L["Find me"] = "Encuéntrame"
L["Menu"] = "Menú"
L["Open the map"] = "Abrir el mapa"
L["the game doesn't let addons open or close Blizzard's map in combat."] = "el juego no deja que un addon abra o cierre el mapa de Blizzard en combate."
L["%s also has a world map. Which one should the map key open? You can change it later in OpenMap's menu (/openmap)."] = "%s también tiene un mapa del mundo. ¿Cuál debe abrir la tecla del mapa? Lo puedes cambiar después en el menú de OpenMap (/openmap)."
L["The other one"] = "El otro"
L["version %s, %d images loaded, %d failed, %.0f fps, %.1f MB of Lua"] = "versión %s, %d imágenes cargadas, %d con fallos, %.0f fps, %.1f MB de Lua"
L["The Veiled Sea"] = "Mar de la Bruma"
L["The Great Sea"] = "Mare Magnum"
L["The Forbidding Sea"] = "Mar Adusto"
L["test on: open and close the map with its key, in combat too. Then /openmap test again."] = "prueba activada: abre y cierra el mapa con su tecla, también en combate. Después escribe /openmap test otra vez."
L["the test is on: use the map's key. /openmap test ends it."] = "la prueba está activada: usa la tecla del mapa. /openmap test la termina."
L["test over: opened %d times, %d in combat, %d actions blocked."] = "prueba terminada: abierto %d veces, %d en combate, %d acciones bloqueadas."
L["the test can only be turned on or off out of combat."] = "la prueba solo se puede activar o quitar fuera de combate."
L["Unexplored land"] = "Zonas sin explorar"
L["Darkened"] = "Oscurecidas"
L["Hidden"] = "Ocultas"
L["Shown"] = "Visibles"
L["The map opens on"] = "El mapa se abre en"
L["My character"] = "Mi personaje"
L["Where I left it"] = "Donde lo dejé"
L["Window size"] = "Tamaño de la ventana"
L["The map key opens"] = "La tecla del mapa abre"
L["The game's map or another addon's"] = "El mapa del juego o el de otro addon"
L["Show"] = "Mostrar"
L["The game's terrain, zoomed in"] = "El terreno del juego, de cerca"
L["Zone levels"] = "Niveles de las zonas"
L["Coordinates"] = "Coordenadas"

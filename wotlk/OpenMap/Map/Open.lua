-- Opening the map: the world map's key where the stitched map shows the player or in a dungeon there's a map of,
-- Blizzard's map elsewhere (battlegrounds). No function of Blizzard's is replaced: the key is bound over
-- while OpenMap has it, which the client only allows out of combat.

local _, ns = ...
local L = ns.L

local Open = {}
ns.Open = Open

local ACTION = "OPENMAP_TOGGLE"
local owner = CreateFrame("Frame")
local bound = ""             -- the keys OpenMap has now

-- takes or gives back the world map's keys, as things stand; in combat it has to wait. Blizzard's map has them
-- back while it's open: at its full size it takes the keyboard, and closes only for a key that's its own.
local fight = false          -- one is on, or about to begin: what's set then has to do until it ends
function Open.Update()
	if InCombatLockdown() then return end
	local theirs = WorldMapFrame:IsShown() and not (fight and not WorldMapFrame:IsProtected())
	local keys = ns.Get("mapAddon") == "openmap" and not theirs and (ns.Position.InWorld() or ns.DungeonMap.Here()) and { GetBindingKey("TOGGLEWORLDMAP") } or {}
	local want = table.concat(keys, " ")
	if want == bound then return end
	bound = want
	ClearOverrideBindings(owner)
	for _, key in ipairs(keys) do SetOverrideBinding(owner, true, key, ACTION) end
end

-- opens or closes Blizzard's map; false if the client doesn't let an addon now
function Open.Blizzard()
	if InCombatLockdown() and WorldMapFrame:IsProtected() then
		ns.Say(L["the game doesn't let addons open or close Blizzard's map in combat."])
		return false
	end
	ns.Window.Close()
	ToggleFrame(WorldMapFrame)
	return true
end

function Open.Toggle()
	if ns.Window.IsOpen() then
		ns.Window.Close()
	elseif WorldMapFrame:IsShown() then
		Open.Blizzard()
	elseif ns.Position.InWorld() or ns.DungeonMap.Here() then
		ns.Window.Open()
	elseif not Open.Blizzard() then
		ns.Window.Open()
	end
end

BINDING_HEADER_OPENMAP = "OpenMap"
BINDING_NAME_OPENMAP_TOGGLE = L["Open the map"]
OpenMap_Toggle = Open.Toggle

WorldMapFrame:HookScript("OnShow", Open.Update)
WorldMapFrame:HookScript("OnHide", Open.Update)
-- (opened in combat, while the key can't be given back)
WorldMapFrame:HookScript("OnKeyDown", function(_, key)
	if WorldMapFrame:IsShown() and GetBindingFromClick(key) == ACTION then Open.Blizzard() end
end)

ns.OnSetting("mapAddon", Open.Update)
ns.Position.OnMoved(Open.Update)
owner:RegisterEvent("PLAYER_ENTERING_WORLD")
owner:RegisterEvent("PLAYER_REGEN_ENABLED")
owner:RegisterEvent("PLAYER_REGEN_DISABLED")     -- (the last moment before keys can't be bound)
owner:RegisterEvent("UPDATE_BINDINGS")
owner:SetScript("OnEvent", function(_, event)
	if event == "PLAYER_REGEN_DISABLED" then fight = true elseif event == "PLAYER_REGEN_ENABLED" then fight = false end
	Open.Update()
end)

SLASH_OPENMAP1 = "/openmap"
SlashCmdList.OPENMAP = function(msg)
	local word = (msg or ""):lower():match("^%s*(.-)%s*$")
	if word == "status" then
		UpdateAddOnMemoryUsage()
		ns.Say(L["version %s, %d images loaded, %d failed, %.0f fps, %.1f MB of Lua"]:format(GetAddOnMetadata("OpenMap", "Version") or "?",
			ns.Layers.made, ns.Layers.failed, GetFramerate(), GetAddOnMemoryUsage("OpenMap") / 1024))
	elseif word == "welcome" then
		ns.Welcome.Open()
	elseif ns.Window.IsOpen() then
		ns.Window.Close()
	else
		ns.Window.Open()
	end
end

-- Opening the map: the world map's key where the stitched map shows the player, Blizzard's map elsewhere
-- (instances, battlegrounds, Outland, Northrend). No function of Blizzard's is replaced: the key is bound over
-- while OpenMap has it, which the client only allows out of combat.

local _, ns = ...
local L = ns.L

local Open = {}
ns.Open = Open

local ACTION = "OPENMAP_TOGGLE"
-- addons with a world map of their own; and any that says its category is maps, but these, which only add to one
local RIVALS = { "Mapster", "Magnify", "Carbonite", "Cartographer", "MetaMap" }
local HELPERS = { OpenMap = true, HandyNotes = true, GatherMate = true, GatherMate2 = true, TomTom = true, Routes = true }

local owner = CreateFrame("Frame")
local bound = ""             -- the keys OpenMap has now

-- another addon's map that's loaded: its title, or nil
function Open.Rival()
	for _, name in ipairs(RIVALS) do
		if IsAddOnLoaded(name) then return GetAddOnMetadata(name, "Title") or name end
	end
	for i = 1, GetNumAddOns() do
		local name, title = GetAddOnInfo(i)
		if IsAddOnLoaded(i) and not HELPERS[name] and not name:find("^Questie") then
			local category = GetAddOnMetadata(name, "X-Category")
			if category and (category:lower() == "map" or category:lower() == "maps") then return title or name end
		end
	end
end

local function HasKey()
	if ns.Trial.IsOn() then return false end
	local choice = ns.Get("mapAddon")
	if choice then return choice == "openmap" end
	return not Open.Rival()
end

-- takes or gives back the world map's keys, as things stand; in combat it has to wait. Blizzard's map has them
-- back while it's open: at its full size it takes the keyboard, and closes only for a key that's its own.
local fight = false          -- one is on, or about to begin: what's set then has to do until it ends
function Open.Update()
	if InCombatLockdown() then return end
	local theirs = WorldMapFrame:IsShown() and not (fight and not WorldMapFrame:IsProtected())
	local keys = HasKey() and not theirs and ns.Position.InWorld() and { GetBindingKey("TOGGLEWORLDMAP") } or {}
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
	if ns.Trial.IsOn() then
		ns.Trial.Remind()
	elseif ns.Window.IsOpen() then
		ns.Window.Close()
	elseif WorldMapFrame:IsShown() then
		Open.Blizzard()
	elseif ns.Position.InWorld() then
		ns.Window.Open()
	elseif not Open.Blizzard() then
		ns.Window.Open()
	end
end

BINDING_HEADER_OPENMAP = "OpenMap"
BINDING_NAME_OPENMAP_TOGGLE = L["Open the map"]
OpenMap_Toggle = Open.Toggle

local function Ask()
	if ns.Get("mapAddon") then return end
	local rival = Open.Rival()
	if rival then StaticPopup_Show("OPENMAP_RIVAL", rival) end
end

StaticPopupDialogs.OPENMAP_RIVAL = {
	text = L["%s also has a world map. Which one should the map key open? You can change it later in OpenMap's menu (/openmap)."],
	button1 = "OpenMap",
	button2 = L["The other one"],
	OnAccept = function() ns.Set("mapAddon", "openmap") end,
	OnCancel = function(_, _, reason)
		if reason == "clicked" then ns.Set("mapAddon", "other") end      -- (not Escape: asked again next time)
	end,
	timeout = 0,
	whileDead = 1,
	hideOnEscape = 1,
	noCancelOnEscape = 1,
}

WorldMapFrame:HookScript("OnShow", Open.Update)
WorldMapFrame:HookScript("OnHide", Open.Update)
-- (opened in combat, while the key can't be given back)
WorldMapFrame:HookScript("OnKeyDown", function(_, key)
	if WorldMapFrame:IsShown() and GetBindingFromClick(key) == ACTION then Open.Blizzard() end
end)

ns.OnSetting("mapAddon", Open.Update)
ns.Position.OnMoved(Open.Update)
local asked = false
owner:RegisterEvent("PLAYER_ENTERING_WORLD")
owner:RegisterEvent("PLAYER_REGEN_ENABLED")
owner:RegisterEvent("PLAYER_REGEN_DISABLED")     -- (the last moment before keys can't be bound)
owner:RegisterEvent("UPDATE_BINDINGS")
owner:SetScript("OnEvent", function(_, event)
	if event == "PLAYER_REGEN_DISABLED" then fight = true elseif event == "PLAYER_REGEN_ENABLED" then fight = false end
	Open.Update()
	if event == "PLAYER_ENTERING_WORLD" and not asked then
		asked = true
		Ask()
	end
end)

SLASH_OPENMAP1 = "/openmap"
SlashCmdList.OPENMAP = function(msg)
	local word = (msg or ""):lower():match("^%s*(.-)%s*$")
	if word == "test" then
		ns.Trial.Toggle()
	elseif ns.Trial.IsOn() then
		ns.Trial.Remind()
	elseif word == "status" then
		UpdateAddOnMemoryUsage()
		ns.Say(L["version %s, %d images loaded, %d failed, %.0f fps, %.1f MB of Lua"]:format(GetAddOnMetadata("OpenMap", "Version") or "?",
			ns.Layers.made, ns.Layers.failed, GetFramerate(), GetAddOnMemoryUsage("OpenMap") / 1024))
	elseif ns.Window.IsOpen() then
		ns.Window.Close()
	else
		ns.Window.Open()
	end
end

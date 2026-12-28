-- A trial, for this session only: /openmap test puts the map inside Blizzard's own world map window, opened by
-- the game's own key, and writes down whether the client stops anything, in combat above all. /openmap test again
-- says what happened and puts everything back.

local _, ns = ...
local L = ns.L

local Trial = {}
ns.Trial = Trial

local seen                                   -- while it's on: { opened, fought, blocked = { ... } }
local events = CreateFrame("Frame")

function Trial.IsOn() return seen ~= nil end

-- while it's on nothing of ours opens the map: only the game's key does, or it'd be our doing if that's stopped
function Trial.Remind()
	ns.Say(L["the test is on: use the map's key. /openmap test ends it."])
end

events:SetScript("OnEvent", function(_, event, addon, what)
	if not seen or #seen.blocked >= 5 then return end
	table.insert(seen.blocked, ("%s %s: %s%s"):format(event == "ADDON_ACTION_FORBIDDEN" and "forbidden" or "blocked",
		tostring(addon), tostring(what), InCombatLockdown() and " (combat)" or ""))
end)

WorldMapFrame:HookScript("OnShow", function()
	if not seen then return end
	ns.Window.Refit()
	seen.opened = seen.opened + 1
	if InCombatLockdown() then seen.fought = seen.fought + 1 end
end)

local function Start()
	ns.Window.Host(WorldMapFrame, WorldMapDetailFrame)
	seen = { opened = 0, fought = 0, blocked = {} }
	events:RegisterEvent("ADDON_ACTION_BLOCKED")
	events:RegisterEvent("ADDON_ACTION_FORBIDDEN")
	ns.Open.Update()
	ns.Say(L["test on: open and close the map with its key, in combat too. Then /openmap test again."])
end

local function Stop()
	local was = seen
	seen = nil
	events:UnregisterEvent("ADDON_ACTION_BLOCKED")
	events:UnregisterEvent("ADDON_ACTION_FORBIDDEN")
	ns.Window.Host(nil)
	ns.Open.Update()
	ns.Say(L["test over: opened %d times, %d in combat, %d actions blocked."]:format(was.opened, was.fought, #was.blocked))
	for _, line in ipairs(was.blocked) do ns.Say(line) end
end

function Trial.Toggle()
	if InCombatLockdown() then
		ns.Say(L["the test can only be turned on or off out of combat."])
	elseif seen then
		Stop()
	else
		Start()
	end
end

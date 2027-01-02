-- Word of a newer version. An addon can't ask the internet: those who have OpenMap tell each other theirs, in the guild and the
-- group, out of sight. It's said once a session: a line in the chat, and one at the foot of the settings the first time they're open.

local _, ns = ...
local L = ns.L

local Update = {}
ns.Update = Update

local Look, Panel = ns.Look, ns.Panel
local ADDRESS = "https://github.com/LimitXR/openmap-wotlk/releases/latest"
local PREFIX = "OpenMap"
local LINK = "player::openmap"               -- (a player with no name: the game's own code does nothing with it)
local AGAIN = 60                             -- seconds: back sooner than that, it's the same session (/reload)
local OLD = 30 * 86400                       -- seconds a version nobody has spoken of since is believed for
local FIRST, QUIET, FOOT = 8, 60, 18         -- seconds after entering to speak, and between two answers; the line's height

local mine = GetAddOnMetadata("OpenMap", "Version") or ""
local out = GetAddOnMetadata("OpenMap", "X-Released") == mine      -- (package.py's zip says so)
local says = out and mine or "0.0.0"          -- (one that's only being tried isn't told of: it still asks)
local kept = {}                              -- version and heard: the newest and when; told, seen: this session's; left: when it ended

local function Parts(v)
	local a, b, c = tostring(v):match("^(%d%d?%d?)%.(%d%d?%d?)%.(%d%d?%d?)$")
	if a then return a * 1000000 + b * 1000 + c end
end
local function Newer(a, b)
	a, b = Parts(a), Parts(b)
	return a and b and a > b or false
end

-- the version that's newer than this one, if there is
function Update.Newest()
	if Newer(kept.version, mine) and ns.IsNumber(kept.heard, time() - OLD, time() + 86400) then return kept.version end
end

--------------------------------------------------------------------------------
-- saying so
--------------------------------------------------------------------------------
StaticPopupDialogs.OPENMAP_UPDATE = {
	text = L["The game can't open web pages. Copy this address with Ctrl+C and open it in your browser:"],
	button1 = CLOSE,
	hasEditBox = 1,
	hasWideEditBox = 1,
	maxLetters = 255,
	OnShow = function(self)
		local box = self.wideEditBox or self.editBox
		box:SetText(ADDRESS)
		box:SetFocus()
		box:HighlightText()
	end,
	EditBoxOnEscapePressed = function(self) self:GetParent():Hide() end,
	timeout = 0,
	whileDead = 1,
	hideOnEscape = 1,
}
local function Address() StaticPopup_Show("OPENMAP_UPDATE") end
DEFAULT_CHAT_FRAME:HookScript("OnHyperlinkClick", function(_, link) if link == LINK then Address() end end)

local function Tell()
	local new = Update.Newest()
	if not new or kept.told == new then return end
	kept.told = new
	ns.Say(L["version %s is out (you have %s)."]:format(new, mine) .. " |cff71d5ff|H" .. LINK .. "|h[" .. L["Get the link"] .. "]|h|r")
end

local menu, scroll = Panel.menu, Panel.scroll
local tall = scroll:GetHeight()
local line = CreateFrame("Button", nil, menu)
Update.line = line
line:SetHeight(FOOT)
line:SetPoint("BOTTOMRIGHT", menu, "BOTTOMRIGHT", -24, 12)
line:Hide()
line.link = Look.Text(line, "GameFontNormalSmall", L["Get the link"])
line.link:SetPoint("RIGHT", line, "RIGHT", 0, 0)
line.text = Look.Text(line, "GameFontDisableSmall")
line.text:SetPoint("RIGHT", line.link, "LEFT", -6, 0)
line:SetScript("OnClick", Address)
line:SetScript("OnEnter", function() line.link:SetTextColor(1, 1, 1) end)
line:SetScript("OnLeave", function() line.link:SetTextColor(1, 0.82, 0) end)

-- (the page over it is that much shorter)
local function Line()
	local new = Update.Newest()
	local on = new and kept.seen ~= new or false
	if on then
		line.text:SetText(L["Version %s is out, you have %s."]:format(new, mine))
		line:SetWidth(line.text:GetStringWidth() + line.link:GetStringWidth() + 6)
	end
	Look.Show(line, on)
	scroll:SetHeight(on and tall - FOOT or tall)
end
menu:HookScript("OnShow", Line)
menu:HookScript("OnHide", function() if line:IsShown() then kept.seen = Update.Newest() end end)

--------------------------------------------------------------------------------
-- telling each other
--------------------------------------------------------------------------------
local due, answered = {}, {}                 -- [channel] = when to speak there, and when it last answered
local clock = CreateFrame("Frame")
clock:Hide()
local function Later(channel, seconds)
	due[channel] = due[channel] or GetTime() + seconds
	clock:Show()
end

local function Group()
	local _, kind = IsInInstance()
	if kind == "pvp" then return "BATTLEGROUND" end
	return GetNumRaidMembers() > 0 and "RAID" or GetNumPartyMembers() > 0 and "PARTY" or nil
end

clock:SetScript("OnUpdate", function()
	local now = GetTime()
	for channel, at in pairs(due) do
		if now >= at then
			due[channel] = nil
			if channel == "TELL" then
				Tell()
			elseif channel == Group() or channel == "GUILD" and IsInGuild() then
				answered[channel] = now
				SendAddonMessage(PREFIX, "V:" .. says, channel)
			end
		end
	end
	if not next(due) then clock:Hide() end
end)

local function Hear(said, channel)
	local theirs = said:match("^V:([%d%.]+)$")
	if not theirs or not Parts(theirs) then return end
	if Newer(theirs, mine) then
		if not Newer(Update.Newest(), theirs) then kept.version, kept.heard = theirs, time() end
		Later("TELL", 1)
		if menu:IsShown() then
			Line()
			Panel.Refresh()
		end
	elseif out and Newer(mine, theirs) and (channel == "GUILD" or channel == Group()) then
		-- (one answer does for everybody: whoever's first)
		if GetTime() - (answered[channel] or -QUIET) >= QUIET then Later(channel, 1 + math.random() * 5) end
		return
	end
	if not Newer(mine, theirs) then
		due[channel] = nil
		answered[channel] = GetTime()
	end
end

local group                                  -- the one it's spoken in
local function Joined()
	local now = Group()
	if now and now ~= group and Parts(mine) then Later(now, 2 + math.random() * 3) end
	group = now
end

local started = false
clock:RegisterEvent("PLAYER_ENTERING_WORLD")
clock:RegisterEvent("PARTY_MEMBERS_CHANGED")
clock:RegisterEvent("RAID_ROSTER_UPDATE")
clock:RegisterEvent("CHAT_MSG_ADDON")
clock:RegisterEvent("PLAYER_LOGOUT")
clock:SetScript("OnEvent", function(_, event, prefix, said, channel, sender)
	if event == "CHAT_MSG_ADDON" then
		if prefix == PREFIX and type(said) == "string" and sender ~= UnitName("player") then Hear(said, channel) end
	elseif event == "PLAYER_LOGOUT" then
		kept.left = time()
	else
		if not started and event == "PLAYER_ENTERING_WORLD" then
			started = true
			Later("TELL", FIRST)
			if Parts(mine) then Later("GUILD", FIRST + math.random() * 4) end
		end
		Joined()
	end
end)

ns.OnLoaded(function()
	kept = ns.Kept("update")
	if not ns.IsNumber(kept.left, time() - AGAIN, time() + AGAIN) then kept.told, kept.seen = nil, nil end
end)

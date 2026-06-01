from Screens.Screen import Screen
from enigma import getDesktop
import os

def getDesktopSize():
    s = getDesktop(0).size()
    return (s.width(), s.height())

def isHD():
    desktopSize = getDesktopSize()
    return desktopSize[0] == 1280

def getversioninfo():
    currversion = '1.3'
    version_file = '/usr/lib/enigma2/python/Plugins/Extensions/MixAudio/version'
    if os.path.exists(version_file):
        try:
            with open(version_file, 'r') as fp:
                for line in fp:
                    if 'version' in line:
                        currversion = line.split('=')[1].strip()
        except Exception:
            pass
    return currversion

Ver = getversioninfo()

SKIN_IPAudioSetup_ICONE = """
    <screen name="IPAudioSetup" position="center,center" size="860,500" title="MixAudio Setup" backgroundColor="#80000000" flags="wfNoBorder">
        <eLabel position="0,0" size="860,500" backgroundColor="#CC000000" cornerRadius="20" zPosition="-2" />
        <eLabel position="0,0" size="860,2"   backgroundColor="#40ffffff" zPosition="5" />
        <eLabel position="0,0" size="2,500"   backgroundColor="#40ffffff" zPosition="5" />
        <eLabel position="858,0" size="2,500" backgroundColor="#15000000" zPosition="5" />
        <eLabel position="0,498" size="860,2" backgroundColor="#15000000" zPosition="5" />
        <eLabel position="15,15" size="830,420" backgroundColor="#60000000" cornerRadius="15" zPosition="0" />
        <widget position="25,25" size="810,400" name="config" backgroundColor="#20000000" backgroundColorSelected="#1e3a5f" foregroundColor="#e8e8e8" foregroundColorSelected="#ffffff" itemHeight="40" font="Regular;22" scrollbarMode="showOnDemand" scrollbarWidth="6" scrollbarBackgroundColor="#30ffffff" scrollbarForegroundColor="#FFD700" transparent="1" zPosition="2" />
        <eLabel position="15,445" size="830,45" backgroundColor="#40000000" cornerRadius="10" zPosition="0" />
        <eLabel position="25,450"  size="160,34" backgroundColor="#30e94560" cornerRadius="8" zPosition="1" />
        <eLabel position="27,452"  size="156,30" backgroundColor="#e94560"   cornerRadius="6" zPosition="2" />
        <eLabel text="&#x2715;" position="32,452" size="32,30" font="Bold;20" halign="center" valign="center" foregroundColor="#ffffff" transparent="1" zPosition="3" />
        <widget source="red_key" render="Label" position="64,452" size="116,30" font="Bold;17" halign="center" valign="center" foregroundColor="#ffffff" transparent="1" zPosition="3" />
        <eLabel position="350,450" size="160,34" backgroundColor="#2500e5bc" cornerRadius="8" zPosition="1" />
        <eLabel position="352,452" size="156,30" backgroundColor="#00e5bc"   cornerRadius="6" zPosition="2" />
        <eLabel text="&#x2714;" position="357,452" size="32,30" font="Bold;20" halign="center" valign="center" foregroundColor="#101015" transparent="1" zPosition="3" />
        <widget source="green_key" render="Label" position="389,452" size="116,30" font="Bold;17" halign="center" valign="center" foregroundColor="#101015" transparent="1" zPosition="3" />
        <eLabel position="675,450" size="160,34" backgroundColor="#253498db" cornerRadius="8" zPosition="1" />
        <eLabel position="677,452" size="156,30" backgroundColor="#3498db"   cornerRadius="6" zPosition="2" />
        <eLabel text="&#x2702;" position="682,452" size="32,30" font="Bold;20" halign="center" valign="center" foregroundColor="#ffffff" transparent="1" zPosition="3" />
        <widget source="blue_key" render="Label" position="714,452" size="116,30" font="Bold;17" halign="center" valign="center" foregroundColor="#ffffff" transparent="1" zPosition="3" />
    </screen>"""

SKIN_IPAudioScreen_GRID = """
    <screen name="IPAudio" position="0,0" size="1920,1080" title="MixAudio" backgroundColor="#80000000" flags="wfNoBorder">
        <eLabel position="0,0" size="1920,115" backgroundColor="#99000000" zPosition="-1" />
        <eLabel position="18,18" size="74,74" backgroundColor="#3498DB" cornerRadius="37" zPosition="3" />
        <eLabel text="&#xf26c;" position="18,18" size="74,74" font="FA;40" halign="center" valign="center" foregroundColor="#FFFFFF" transparent="1" zPosition="4" />
        
        <widget name="server" position="106,24" size="700,64" font="Bold;36" halign="left" foregroundColor="#FFFFFF" transparent="1" valign="center" zPosition="2" />
        
        <eLabel position="853,22" size="214,68" backgroundColor="#40ffffff" cornerRadius="12" zPosition="1" />
        <eLabel position="855,24" size="210,64" backgroundColor="#3498DB" cornerRadius="10" zPosition="1" />
        <eLabel position="855,24" size="210,2" backgroundColor="#FFD700" zPosition="2" />
        <widget source="global.CurrentTime" render="Label" position="855,26" size="210,60" font="Bold;38" halign="center" valign="center" foregroundColor="#FFFFFF" transparent="1" zPosition="3">
            <convert type="ClockToText">Format:%H:%M</convert>
        </widget>
        
        <eLabel position="1618,28" size="264,54" backgroundColor="#40ffffff" cornerRadius="12" zPosition="1" />
        <eLabel position="1620,30" size="260,50" backgroundColor="#3498DB" cornerRadius="10" zPosition="1" />
        <eLabel position="1620,30" size="260,2" backgroundColor="#FFD700" zPosition="2" />
        <widget source="global.CurrentTime" render="Label" position="1620,32" size="260,46" font="Bold;30" halign="center" valign="center" foregroundColor="#FFFFFF" transparent="1" zPosition="3">
            <convert type="ClockToText">Format:%d.%m.%Y</convert>
        </widget>

        <eLabel position="0,116" size="1920,2" backgroundColor="#50ffffff" zPosition="1" />
        <eLabel position="0,118" size="1920,54" backgroundColor="#99000000" zPosition="1" />
        
        <widget name="event_name" position="18,120" size="1880,50" font="Bold;30" halign="left" valign="center" foregroundColor="#FFFFFF" transparent="1" zPosition="2" />
        
        <eLabel position="0,173" size="1920,2" backgroundColor="#40ffffff" zPosition="1" />
        
        <widget name="list" position="0,175" size="1920,798" backgroundColor="#00000000" backgroundColorSelected="#00000000" foregroundColor="#ffffff" foregroundColorSelected="#000000" selectionDisabled="1" itemHeight="258" scrollbarMode="showNever" transparent="1" zPosition="2" />
        
        <eLabel position="0,975" size="1920,3"   backgroundColor="#50ffffff" zPosition="1" />
        <eLabel position="0,978" size="1920,102" backgroundColor="#99000000" zPosition="-1" />
        
        <eLabel position="18,990"  size="148,64" backgroundColor="#30e94560" cornerRadius="10" zPosition="1" />
        <eLabel position="20,992"  size="144,60" backgroundColor="#e94560"   cornerRadius="8"  zPosition="2" />
        <widget name="key_red"    position="20,992"  size="144,60" font="Bold;21" halign="center" valign="center" transparent="1" foregroundColor="#ffffff" zPosition="3" />
        
        <eLabel position="178,990" size="148,64" backgroundColor="#2500e5bc" cornerRadius="10" zPosition="1" />
        <eLabel position="180,992" size="144,60" backgroundColor="#00e5bc"   cornerRadius="8"  zPosition="2" />
        <widget name="key_green"  position="180,992" size="144,60" font="Bold;21" halign="center" valign="center" transparent="1" foregroundColor="#101015" zPosition="3" />
        
        <eLabel position="338,990" size="148,64" backgroundColor="#25FFD700" cornerRadius="10" zPosition="1" />
        <eLabel position="340,992" size="144,60" backgroundColor="#FFD700"   cornerRadius="8"  zPosition="2" />
        <widget name="key_yellow" position="340,992" size="144,60" font="Bold;21" halign="center" valign="center" transparent="1" foregroundColor="#101015" zPosition="3" />
        
        <eLabel position="498,990" size="148,64" backgroundColor="#253498db" cornerRadius="10" zPosition="1" />
        <eLabel position="500,992" size="144,60" backgroundColor="#3498db"   cornerRadius="8"  zPosition="2" />
        <widget name="key_blue"   position="500,992" size="144,60" font="Bold;21" halign="center" valign="center" transparent="1" foregroundColor="#ffffff" zPosition="3" />
        
        <widget name="sync" position="650,990" size="1250,64" font="Bold;24" halign="right" foregroundColor="#FFFFFF" transparent="1" valign="center" zPosition="3" />
        
        <widget name="connection" position="0,0" size="0,0" font="Regular;1" transparent="1" />
    </screen>"""

SKIN_IPAudioScreen_ICONE = SKIN_IPAudioScreen_GRID
SKIN_IPAudioScreen_Light = SKIN_IPAudioScreen_GRID
SKIN_IPAudioSetup_Light  = SKIN_IPAudioSetup_ICONE

SKIN_IPAudioPlaylist_ICONE = """
    <screen name="IPAudioPlaylist" position="40,40" size="900,1000" title="MixAudio Playlist" backgroundColor="#80000000" flags="wfNoBorder">
        <eLabel position="0,0" size="900,1000" backgroundColor="#CC000000" cornerRadius="25" zPosition="-2" />
        <eLabel position="0,0" size="900,2"    backgroundColor="#40ffffff" zPosition="5" />
        <eLabel position="0,0" size="2,1000"   backgroundColor="#40ffffff" zPosition="5" />
        <eLabel position="898,0" size="2,1000" backgroundColor="#15000000" zPosition="5" />
        <eLabel position="0,998" size="900,2"  backgroundColor="#15000000" zPosition="5" />
        <eLabel position="0,0" size="900,95" backgroundColor="#CC000000" cornerRadius="25" zPosition="-1" />
        <eLabel position="20,18" size="64,64" backgroundColor="#409b59b6" cornerRadius="32" zPosition="2" />
        <eLabel position="23,21" size="58,58" backgroundColor="#9b59b6"   cornerRadius="29" zPosition="3" />
        <eLabel text="&#x2630;" position="23,21" size="58,58" font="Bold;32" halign="center" valign="center" foregroundColor="#ffffff" transparent="1" zPosition="4" />
        <eLabel text="My Playlist" position="100,28" size="350,45" font="Bold;38" foregroundColor="#FFD700" transparent="1" zPosition="2" />
        
        <eLabel position="616,18" size="263,63" backgroundColor="#40ffffff" cornerRadius="14" zPosition="0" />
        <eLabel position="618,20" size="259,59" backgroundColor="#3498DB" cornerRadius="12" zPosition="1" />
        <eLabel position="618,20" size="259,2" backgroundColor="#FFD700" zPosition="2" />
        <widget source="global.CurrentTime" render="Label" position="635,25" size="230,50" font="Bold;36" halign="center" valign="center" foregroundColor="#FFFFFF" transparent="1" zPosition="3">
            <convert type="ClockToText">Format:%H:%M</convert>
        </widget>
        
        <eLabel position="25,92"   size="850,2"   backgroundColor="#300f3460" zPosition="2" />
        <eLabel position="15,108"  size="870,760" backgroundColor="#60000000" cornerRadius="20" zPosition="0" />
        <widget name="list" position="25,118" size="850,740" backgroundColor="#20000000" backgroundColorSelected="#1e3a5f" foregroundColor="#e8e8e8" foregroundColorSelected="#ffffff" scrollbarMode="showOnDemand" itemHeight="65" scrollbarWidth="6" scrollbarBackgroundColor="#30ffffff" scrollbarForegroundColor="#FFD700" transparent="1" zPosition="2" />
        <eLabel position="15,878" size="870,45" backgroundColor="#CC000000" cornerRadius="10" zPosition="1" />
        <widget name="server" position="30,885" size="840,32" font="Regular;24" halign="center" valign="center" foregroundColor="#707070" transparent="1" zPosition="2" />
        <widget name="event_name" position="0,0" size="0,0" font="Regular;1" transparent="1" />
        <widget name="sync"       position="0,0" size="0,0" font="Regular;1" transparent="1" />
        <eLabel position="15,932" size="870,55" backgroundColor="#CC000000" cornerRadius="12" zPosition="0" />
        <eLabel position="48,938"  size="284,44" backgroundColor="#2500e5bc" cornerRadius="12" zPosition="1" />
        <eLabel position="50,940"  size="280,40" backgroundColor="#00e5bc"   cornerRadius="10" zPosition="2" />
        <widget name="key_green" position="50,940" size="280,40" font="Bold;20" halign="center" valign="center" transparent="1" foregroundColor="#101015" zPosition="3" />
        <eLabel position="568,938" size="284,44" backgroundColor="#30e94560" cornerRadius="12" zPosition="1" />
        <eLabel position="570,940" size="280,40" backgroundColor="#e94560"   cornerRadius="10" zPosition="2" />
        <widget name="key_red" position="570,940" size="280,40" font="Bold;20" halign="center" valign="center" transparent="1" foregroundColor="#ffffff" zPosition="3" />
    </screen>"""

SKIN_IPAudioPlaylist_Light = SKIN_IPAudioPlaylist_ICONE

SKIN_TimeshiftCounter = """
<screen name="TimeshiftCounter" position="center,center" size="220,220" backgroundColor="transparent" flags="wfNoBorder" zPosition="10">
    <widget name="counter" position="0,0" size="220,220" font="Digital;80" halign="center" valign="center" foregroundColor="#FFFFFF" transparent="1" zPosition="1" />
</screen>"""
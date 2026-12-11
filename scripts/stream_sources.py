"""Reviewed HTTPS stream endpoints with a broadcaster attribution reference.

Sources can be broadcaster-operated or a public station provider. Reverify live
audio, not an HTTP status or directory entry, before changing this allowlist.
"""
SOURCES = {
    'radio-hala': (('https://hala-alrayamedia.radioca.st/;', 'https://www.hala.jo/استماع-للبث-المباشر/'),),
    'radio-fann': (('https://fann.fm/streams/icecast/stream2', 'https://fann.fm/ar'),),
    'rotana-jordan': (('https://radiorotana.com/streams/icecast/stream', 'https://radiorotana.com/ar'),),
    'husna-fm': (('https://s10.voscast.com:10441/stream', 'https://husna.fm/'),),
    'hayat-fm': (('https://dc1.serverse.com/proxy/kjxwtpdt/stream', 'https://hayat.fm/'),),
    'mazaj-fm': (('https://mazajfm.ice.infomaniak.ch/mazajfm-192.mp3', 'https://mazaj.fm/'),),
    'mood-fm': (('https://securestreams2.autopo.st:1241/live', 'https://www.mood.fm/'),),
    'play-fm': (('https://play995.radioca.st//stream', 'https://play.jo/'),),
    'ain-radio': (('https://radio.ainfm.site/ainfm', 'https://ainfm.com/'),),
}

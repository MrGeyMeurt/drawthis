from kit import Diagram
d = Diagram("Homelab et sauvegardes")
nc = d.block("Nextcloud", "fichiers", "violet", 430, 260)
jf = d.block("Jellyfin", "médias", "violet", 430, 390)
ssd = d.block("SSD système", "interne · 1 To", "bleu", 690, 325, shape="cylinder")
mini = d.container("Mini PC · Debian 13", [nc, jf, ssd], pad=30)
usb = d.block("Disque USB", "externe · 2 To", "violet", ssd.cx, 620, shape="cylinder")
d.badge(usb, "non chiffré", "rouge")
home = d.container("Chez moi", [mini, usb], pad=40)
laptop = d.block("Portable", "Windows", "gris", 110, home.cy)
remote = d.block("Stockage distant", "sauvegardes", "violet", home.right + 330, ssd.cy, shape="cylinder")
d.badge(remote, "chiffré", "vert")
d.container("Site distant", [remote], pad=40)
miss = d.block("Copie hors ligne", "manquante", "rouge", remote.cx, 620, dashed=True)

d.arrow(laptop, home, sides=("right", "left"), color="bleu", dashed=True, label="VPN")
d.arrow(ssd, remote, sides=("right", "left"), color="orange", dashed=True, label="sauvegarde chiffrée",
        label_at=(home.right + 14, ssd.cy - 30))
d.arrow(ssd, usb, sides=("bottom", "top"), color="gris", dashed=True, label="copie à la main")
d.legend([("gris", "appareil"), ("violet", "service, disque externe"), ("bleu", "disque interne"),
          ("rouge", "manquant, non chiffré"), ("ligne", "bleu", True, "VPN"),
          ("ligne", "orange", True, "sauvegarde")])
d.save()

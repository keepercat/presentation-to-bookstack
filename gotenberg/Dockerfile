# Gotenberg + free substitute fonts (Carlito ~ Calibri, Caladea ~ Cambria, Liberation ~ Arial/Times/Courier)
# + Microsoft Core Fonts (Arial, Times, Verdana, Georgia, Trebuchet, ...), which are only downloaded at build time
# by ttf-mscorefonts-installer – no font files are stored in the repository.
# By building this image you accept the Microsoft EULA of the Core Fonts yourself (see README).
# Further licensed fonts can be added optionally via the ./fonts mount.
FROM gotenberg/gotenberg:8
USER root
RUN sed -i 's/^Components: main$/Components: main contrib/' /etc/apt/sources.list.d/debian.sources \
 && echo "ttf-mscorefonts-installer msttcorefonts/accepted-mscorefonts-eula select true" | debconf-set-selections \
 && apt-get update && apt-get install -y --no-install-recommends \
      fonts-crosextra-carlito fonts-crosextra-caladea fonts-liberation ttf-mscorefonts-installer \
 && rm -rf /var/lib/apt/lists/*
USER gotenberg
CMD ["gotenberg", "--api-timeout=600s"]

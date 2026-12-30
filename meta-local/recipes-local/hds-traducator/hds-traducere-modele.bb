SUMMARY = "HDSatelit: OPUS-MT translation models for subtitle translation on receiver (hds-traducator)"
DESCRIPTION = "OPUS-MT translation models (Helsinki-NLP, University of Helsinki, CC-BY 4.0) from English to \
French, Italian and Arabic, converted at build time for CTranslate2 (int8, ~70-85 MB each), in \
/usr/share/hds-traducere/<pair>. Each pair is a separate package (hds-traducere-model-<pair>), feed-only: \
the receiver downloads it when the user selects local receiver translation. Original Marian weights are \
downloaded from official OPUS-MT URLs (fixed sha256) and converted with the bundled CTranslate2 converter."
HOMEPAGE = "https://github.com/Helsinki-NLP/Opus-MT"
LICENSE = "CC-BY-4.0"
LIC_FILES_CHKSUM = "file://en-fr/LICENSE-CC-BY-4.0;md5=3e19557ffd5cbc68a1fd63ac8d687a95 \
                    file://en-it/LICENSE-CC-BY-4.0;md5=3e19557ffd5cbc68a1fd63ac8d687a95 \
                    file://en-ar/LICENSE-CC-BY-4.0;md5=3e19557ffd5cbc68a1fd63ac8d687a95"
PV = "1.0.0"
PR = "r1"

OPUS = "https://object.pouta.csc.fi"
SRC_URI = "${OPUS}/OPUS-MT-models/en-fr/opus-2020-02-26.zip;name=enfr;subdir=en-fr;downloadfilename=opus-mt-en-fr-opus-2020-02-26.zip \
           ${OPUS}/OPUS-MT-models/en-it/opus-2019-12-04.zip;name=enit;subdir=en-it;downloadfilename=opus-mt-en-it-opus-2019-12-04.zip \
           ${OPUS}/Tatoeba-MT-models/eng-ara/opus+bt-2021-04-13.zip;name=enar;subdir=en-ar;downloadfilename=opus-mt-en-ar-opus-bt-2021-04-13.zip \
           https://files.pythonhosted.org/packages/ed/36/4f4b679dbf6fa8c14b805b77c097964b47399cafc017d5a2cc6ad2d26b29/ctranslate2-4.9.2-cp314-cp314-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl;name=ct2;unpack=0;downloadfilename=ctranslate2-4.9.2-cp314-cp314-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl"
SRC_URI[enfr.sha256sum] = "fc0a109e336ccfe13a32d9f5a55cbb318bb917a0e7ecd1a6e2ea63ee0a6cb1b4"
SRC_URI[enit.sha256sum] = "20830da8beb8d604dbad2b35c048a8cb73f1053b1a5045b4a019c4cfc7d4ac54"
SRC_URI[enar.sha256sum] = "6ec58a8a86ef2bf86337eb4870899c2476aa2bafb8b9226b5425dbd4f1c36623"
SRC_URI[ct2.sha256sum] = "81d33ffa285c16ae5e3525d800b2c8227163b1e5ffe685416afa11b653e4aba5"

S = "${UNPACKDIR}"
# Keep build output separate from unpacked model sources: do_compile removes ${B}/<pair>.
B = "${WORKDIR}/build-modele"

inherit allarch python3native
DEPENDS = "python3-numpy-native python3-pyyaml-native unzip-native"

# Supported translation pairs. Romanian is intentionally excluded.
HDS_PERECHI = "en-fr en-it en-ar"

do_configure[noexec] = "1"

do_compile() {
    mkdir -p ${B}
    rm -rf ${B}/py
    mkdir -p ${B}/py
    unzip -q -o ${UNPACKDIR}/ctranslate2-4.9.2-cp314-cp314-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl -d ${B}/py
    for p in ${HDS_PERECHI}; do
        rm -rf ${B}/$p
        PYTHONPATH=${B}/py ${PYTHON} -c "import sys; from ctranslate2.converters import OpusMTConverter; \
OpusMTConverter(sys.argv[1]).convert(sys.argv[2], quantization='int8', force=True)" ${S}/$p ${B}/$p
        cp ${S}/$p/LICENSE-CC-BY-4.0 ${B}/$p/LICENSE
        for f in source.spm target.spm README.md; do
            cp ${S}/$p/$f ${B}/$p/$f
        done
        prefix=""
        [ "$p" = "en-ar" ] && prefix=">>ara<<"
        printf '{"pereche": "%s", "prefix": "%s", "licenta": "CC-BY-4.0", "autor": "Helsinki-NLP / OPUS-MT"}\n' "$p" "$prefix" > ${B}/$p/hds-pereche.json
    done
}

do_install() {
    for p in ${HDS_PERECHI}; do
        install -d ${D}${datadir}/hds-traducere/$p
        for f in model.bin config.json shared_vocabulary.json source.spm target.spm LICENSE README.md hds-pereche.json; do
            install -m 0644 ${B}/$p/$f ${D}${datadir}/hds-traducere/$p/$f
        done
    done
}

python () {
    pn = d.getVar('PN')
    pkgs = []
    for p in d.getVar('HDS_PERECHI').split():
        pk = 'hds-traducere-model-' + p
        pkgs.append(pk)
        d.setVar('FILES:' + pk, '${datadir}/hds-traducere/' + p)
        d.setVar('SUMMARY:' + pk, 'OPUS-MT model %s (CTranslate2 int8) for subtitle translation' % p)
        d.setVar('LICENSE:' + pk, 'CC-BY-4.0')
    d.setVar('PACKAGES', pn + ' ' + ' '.join(pkgs))
}

ALLOW_EMPTY:${PN} = "1"
FILES:${PN} = ""

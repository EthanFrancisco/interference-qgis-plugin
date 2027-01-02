"""Writing files with QGIS, and checks on exported ones, shared by the pages."""
import os
import zipfile

from qgis.core import QgsVectorFileWriter


def write_layer(layer, path, context, options):
    """Saves a layer. The first two parts of the answer are the error code and its text."""
    writer = QgsVectorFileWriter
    write = getattr(writer, 'writeAsVectorFormatV3', None) or writer.writeAsVectorFormatV2       # V3 came with QGIS 3.20
    return write(layer, path, context, options)


def broken_xlsx(path):
    """What is wrong with a new workbook, or ''. QGIS can say it is saved when the file is not complete."""
    try:
        with zipfile.ZipFile(path) as z:
            bad = z.testzip()
            if bad is None and any(n.startswith('xl/worksheets/') for n in z.namelist()):
                return ''
            return 'the file is damaged at ' + bad if bad else 'the file has no sheet'
    except (OSError, zipfile.BadZipFile) as e:
        size = os.path.getsize(path) if os.path.isfile(path) else 0
        return 'the file is not complete, %d bytes: %s' % (size, e)

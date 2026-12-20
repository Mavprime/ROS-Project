"""Build the original SCARA visual meshes from millimetre dimensions."""
from collections import defaultdict
from math import cos, pi, sin
from pathlib import Path
import sys
import xml.etree.ElementTree as ET


FINISH = {
    "porcelain": "0.89 0.92 0.94",
    "graphite": "0.105 0.145 0.19",
    "rubber": "0.034 0.048 0.062",
    "alloy": "0.52 0.61 0.69",
    "copper": "1.0 0.32 0.04",
}


class Mesh:
    """Loft convex profiles, with separate surface normals at machined edges."""

    def __init__(self):
        self.faces = defaultdict(list)

    def solid(self, finish, outline, bottom, top, bevel=0):
        # Outline points include a unit outward normal in the horizontal plane.
        def ring(z, inset, slope):
            scale = (1 + slope*slope)**-.5
            return [(x-inset*u, y-inset*v, z, u*scale, v*scale, slope*scale)
                    for x, y, u, v in outline]

        faces = self.faces[finish]
        for height, sign in ((bottom, -1), (top, 1)):
            cap = [(x, y, z, 0, 0, sign) for x, y, z, *_ in ring(height, bevel, 0)]
            if sign < 0:
                cap.reverse()
            for i in range(1, len(cap)-1):
                faces.append((cap[0], cap[i], cap[i+1]))

        bands = [(bottom+bevel, top-bevel, 0, 0, 0)]
        if bevel:
            bands.extend([(bottom, bottom+bevel, bevel, 0, -1),
                          (top-bevel, top, 0, bevel, 1)])
        for z0, z1, inset0, inset1, slope in bands:
            lower = ring(z0, inset0, slope)
            upper = ring(z1, inset1, slope)
            for i in range(len(outline)):
                faces.append((lower[i-1], lower[i], upper[i]))
                faces.append((lower[i-1], upper[i], upper[i-1]))

    def drum(self, finish, x, radius, bottom, top, bevel=0, y=0, count=48):
        angles = [2*pi*i/count for i in range(count)]
        self.solid(finish, [(x+radius*cos(a), y+radius*sin(a), cos(a), sin(a))
                            for a in angles], bottom, top, bevel)

    def panel(self, finish, x, y, length, width, bottom, top, radius, bevel=0,
              taper=0, angle=0):
        outline = []
        for corner, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
            for i in range(7):
                a = (corner+i/6)*pi/2
                u, v = cos(a), sin(a)
                px = sx*(length/2-radius)+u*radius
                py = sy*(width/2-radius-sx*taper)+v*radius
                outline.append((x+px*cos(angle)-py*sin(angle), y+px*sin(angle)+py*cos(angle),
                                u*cos(angle)-v*sin(angle), v*cos(angle)+u*sin(angle)))
        self.solid(finish, outline, bottom, top, bevel)

    def bolts(self, x, radius, z, count=6):
        for i in range(count):
            a = (i+.5)*2*pi/count
            px, py = x+radius*cos(a), radius*sin(a)
            self.drum("alloy", px, 3.6, z-.3, z+1, .4, py, 12)
            self.drum("rubber", px, 2, z+.9, z+1.2, 0, py, 6)

    def bearing(self, axis, offset):
        # Machine a stepped pivot cap along a transverse axis.
        cap = Mesh()
        cap.drum("graphite", 0, 18, -6, 6, 1)
        cap.drum("copper", 0, 14, -7, 7, 1)
        cap.drum("alloy", 0, 10, -8, 8, 1)
        cap.drum("rubber", 0, 5, -9, 9, 0, count=6)

        def rotate(x, y, z, u, v, w):
            if axis == 'x':
                return z+offset, x, y, w, u, v
            return y, z+offset, x, v, w, u

        for finish, faces in cap.faces.items():
            self.faces[finish].extend(tuple(rotate(*p) for p in face) for face in faces)

    def save(self, folder, name):
        root = ET.Element('COLLADA', xmlns='http://www.collada.org/2005/11/COLLADASchema',
                          version='1.4.1')
        add = ET.SubElement
        asset = add(root, 'asset')
        for field in ('created', 'modified'):
            add(asset, field).text = '2026-12-20T00:00:00Z'
        add(asset, 'unit', meter='1', name='meter')
        add(asset, 'up_axis').text = 'Z_UP'
        effects = add(root, 'library_effects')
        materials = add(root, 'library_materials')
        geometries = add(root, 'library_geometries')
        scene = add(add(root, 'library_visual_scenes'), 'visual_scene', id='assembly')
        for finish, faces in self.faces.items():
            key = name+'_'+finish
            effect = add(effects, 'effect', id=key+'-fx')
            technique = add(add(effect, 'profile_COMMON'), 'technique', sid='common')
            phong = add(technique, 'phong')
            for channel, rgb in [('ambient', FINISH[finish]), ('diffuse', FINISH[finish]),
                                 ('specular', '0.32 0.32 0.32' if finish == 'alloy' else '0.12 0.12 0.12')]:
                add(add(phong, channel), 'color').text = rgb+' 1'
            add(add(phong, 'shininess'), 'float').text = '36'
            material = add(materials, 'material', id=key+'-mat', name=key)
            add(material, 'instance_effect', url='#'+key+'-fx')
            mesh = add(add(geometries, 'geometry', id=key, name=key), 'mesh')
            vertices = {}
            indices = [str(vertices.setdefault(p, len(vertices))) for face in faces for p in face]
            for kind, offset, scale in [('pos', 0, .001), ('normal', 3, 1)]:
                label = key+'-'+kind
                source = add(mesh, 'source', id=label)
                array = add(source, 'float_array', id=label+'-data', count=str(3*len(vertices)))
                array.text = ' '.join(f'{c*scale:.7f}' for p in vertices for c in p[offset:offset+3])
                access = add(add(source, 'technique_common'), 'accessor',
                             source='#'+label+'-data', count=str(len(vertices)), stride='3')
                for axis in 'XYZ':
                    add(access, 'param', name=axis, type='float')
            v = add(mesh, 'vertices', id=key+'-verts')
            add(v, 'input', semantic='POSITION', source='#'+key+'-pos')
            triangles = add(mesh, 'triangles', count=str(len(faces)), material=key+'-slot')
            add(triangles, 'input', semantic='VERTEX', source='#'+key+'-verts', offset='0')
            add(triangles, 'input', semantic='NORMAL', source='#'+key+'-normal', offset='1')
            add(triangles, 'p').text = ' '.join(i+' '+i for i in indices)
            node = add(scene, 'node', id=key+'-node', name=key)
            instance = add(node, 'instance_geometry', url='#'+key)
            common = add(add(instance, 'bind_material'), 'technique_common')
            add(common, 'instance_material', symbol=key+'-slot', target='#'+key+'-mat')
        add(add(root, 'scene'), 'instance_visual_scene', url='#assembly')
        ET.ElementTree(root).write(folder/(name+'.dae'), encoding='utf-8', xml_declaration=True)


def beam(upper, telescopic=False):
    m = Mesh()
    # A split shell around the drive, with a recessed service panel.
    m.panel("graphite", 310, 0, 648, 74, -21, -10, 26, 4, taper=8)
    m.panel("copper", 310, 0, 646, 73, -11, -6, 25, 1, taper=8)
    m.panel("porcelain", 310, 0, 648, 76, -7, 23, 26, 6, taper=8)
    m.panel("alloy", 305, 0, 462, 38, 22, 24, 12, .6, taper=4)
    m.panel("graphite", 305, 0, 456, 33, 23, 25, 10, .7, taper=4)
    for i in range(5):
        m.panel("rubber", 110+i*14, 0, 7, 26, 24, 26, 3, .5, angle=-.36)
    for i in range(3):
        m.panel("copper", 480+i*14, 0, 8, 19, 24, 26, 2, .5, angle=-.36)
    m.panel("alloy", 316, 0, 232, 3, 24, 26, 1)
    # Stepped reducer, encoder cover, bearing race and fastener circle.
    m.drum("graphite", 0, 52, -49 if not upper else -38, 30, 4)
    m.drum("alloy", 0, 55, -39, -28, 2)
    m.drum("porcelain", 0, 56, -24, 33, 6)
    m.drum("graphite", 0, 47, 32, 37, 1)
    m.bolts(0, 41, 37, 8)
    m.drum("copper", 0, 33, 36, 42, 1)
    m.drum("graphite", 0, 28, 41, 44, 1)
    m.drum("alloy", 0, 17, 43, 46, 1)
    m.panel("rubber", 10, 0, 12, 3, 45, 46.5, 1)
    if telescopic:
        sleeve = Mesh()
        for finish, faces in m.faces.items():
            sleeve.faces[finish].extend(
                tuple((x*.877, y, z, u, v, w) for x, y, z, u, v, w in face)
                for face in faces)
        sleeve.panel("graphite", 547, 0, 30, 66, -23, 25, 8, 3)
        sleeve.panel("copper", 556, 0, 6, 67, -23, 25, 2, 1)
        return sleeve
    if upper:
        # Guide cartridge surrounding the moving quill.
        m.drum("graphite", 620, 43, -37, 39, 4)
        m.drum("porcelain", 620, 48, -24, 31, 5)
        m.drum("copper", 620, 40, 34, 40, 1)
        m.drum("alloy", 620, 34, 39, 45, 2)
        m.drum("rubber", 620, 22, 44, 47, 1)
        m.bolts(620, 28, 45)
    else:
        m.drum("graphite", 0, 62, -57, -44, 3)
        m.drum("graphite", 620, 50, -25, 24, 4)
        m.drum("alloy", 620, 46, 23, 28, 1)
    return m


def articulated_parts(folder):
    beam(True, telescopic=True).save(folder, 'sleeve')
    rail = Mesh()
    rail.panel("alloy", -117, 0, 240, 45, -14, 15, 7, 3)
    rail.panel("graphite", -115, 0, 225, 19, 14, 17, 5, 1)
    for x in range(-205, -40, 20):
        rail.panel("porcelain", x, 0, 3, 12, 16, 18, 1)
    rail.drum("graphite", 0, 43, -35, 38, 4)
    rail.drum("porcelain", 0, 48, -24, 30, 5)
    rail.drum("copper", 0, 40, 34, 40, 1)
    rail.drum("alloy", 0, 34, 39, 45, 2)
    rail.bolts(0, 28, 45)
    rail.save(folder, 'extension')

    fork = Mesh()
    fork.drum("graphite", 0, 33, 24, 44, 2)
    fork.drum("copper", 0, 34, 33, 38, 1)
    fork.drum("alloy", 0, 25, 43, 47, 1)
    fork.panel("porcelain", 0, 0, 38, 91, 21, 32, 7, 2)
    cross = Mesh()
    cross.panel("graphite", 0, 0, 35, 75, -12, 12, 8, 2)
    cross.panel("alloy", 0, 0, 64, 30, -12, 12, 7, 2)
    flange = Mesh()
    flange.drum("graphite", 0, 34, -39, -26, 2)
    flange.drum("copper", 0, 31, -34, -29, 1)
    for sign in (-1, 1):
        fork.panel("porcelain", 0, sign*40, 35, 11, -9, 28, 5, 2)
        cross.bearing('y', sign*44)
        flange.panel("porcelain", sign*31, 0, 11, 33, -32, 6, 5, 2)
        flange.bearing('x', sign*33)
    fork.save(folder, 'yaw_mount')
    cross.save(folder, 'pitch')
    flange.save(folder, 'flange')


def build(folder):
    folder.mkdir(parents=True, exist_ok=True)
    articulated_parts(folder)
    beam(False).save(folder, 'shoulder')
    beam(True).save(folder, 'elbow')

    slide = Mesh()
    slide.drum("alloy", 0, 15, 92, 411, 1)
    for angle in (0, pi/2, pi, -pi/2):
        slide.panel("graphite", 15*cos(angle), 15*sin(angle), 2, 6, 98, 410, .8, angle=angle)
    slide.drum("graphite", 0, 19, 408, 420, 2)
    slide.drum("copper", 0, 14, 419, 422, 1)
    slide.save(folder, 'quill')
    slide.faces = {finish: [tuple((x, y, z+49, u, v, w) for x, y, z, u, v, w in face)
                            for face in faces] for finish, faces in slide.faces.items()}
    slide.save(folder, 'long_quill')

    wrist = Mesh()
    wrist.drum("graphite", 0, 36, 65, 93, 3)
    wrist.drum("copper", 0, 35, 90, 96, 1)
    wrist.drum("alloy", 0, 30, 95, 102, 2)
    wrist.bolts(0, 24, 102)
    wrist.save(folder, 'lift')

    palm = Mesh()
    palm.panel("porcelain", 0, 0, 138, 200, -6, 6, 16, 3)
    for side in (-1, 1):
        palm.panel("graphite", side*49, 0, 21, 220, 4, 12, 6, 2)
        palm.panel("alloy", side*49, 0, 8, 211, 11, 14, 3, 1)
        palm.panel("graphite", side*74, 0, 18, 98, -10, 6, 7, 2)
        # Open guard frames leave the object visible during transport.
        for y in (-41, 41):
            palm.panel("alloy", side*80, y, 6, 16, -86, 0, 2, 1)
        palm.panel("graphite", side*80, 0, 7, 98, -87, -76, 3, 1)
        palm.panel("copper", 0, side*89, 64, 10, 5, 9, 4, 1)
    palm.save(folder, 'palm')

    jaw = Mesh()
    for x in (-55, 55):
        jaw.panel("graphite", x, 0, 25, 8, -62, 62, 3, 1)
        jaw.panel("alloy", x, 0, 22, 12, 42, 60, 4, 1)
    jaw.panel("graphite", 0, 0, 135, 8, 30, 57, 3, 1)
    jaw.panel("copper", 0, 0, 135, 8, -60, -48, 3, 1)
    jaw.save(folder, 'finger')
    lip = Mesh()
    lip.panel("rubber", 0, 0, 135, 36, -3, 3, 5, 1)
    lip.save(folder, 'shoe')


if __name__ == '__main__':
    build(Path(sys.argv[1]))

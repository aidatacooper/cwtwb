"""Native image navigation and reciprocal buttons on dashboard replacement."""
import base64
import zipfile
import pytest
from cwtwb import TWBEditor
from cwtwb.validator import validate_against_schema,load_workbook_root

PNG="iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="

def board(e,name,target,**opts):
    e.add_dashboard(name,layout=dict(type='container',direction='floating',children=[
        dict(type='navigation_button',target_dashboard=target,absolute=dict(x=1000,y=1000,w=2000,h=2000),**opts)]))

def test_embedded_navigation_image_and_tooltip(tmp_path):
    e=TWBEditor('')
    e.add_dashboard('Target')
    board(e,'Origin','Target',data_base64=PNG,tooltip_text='Next & more')
    board(e,'Target','Origin',data_base64=PNG,tooltip_text='Return')
    out=tmp_path/'demo.twbx'
    e.save(out)
    root=load_workbook_root(out)
    assert not validate_against_schema(root).errors
    a,b=root.findall('dashboards/dashboard//button')
    assert [q.findtext('button-visual-state/tooltip-text') for q in (a,b)]==['Next & more','Return']
    f=a.findtext('button-visual-state/image-path')
    assert f.startswith('Image/') and b.findtext('button-visual-state/image-path')==f
    with zipfile.ZipFile(out) as z:
        assert z.namelist().count(f)==1 and z.read(f)==base64.b64decode(PNG)
    with pytest.raises(ValueError,match='twbx'):
        e.save(tmp_path/'demo.twb')
    for name in ['Target','Origin']:
        e.add_dashboard(name)
    e.save(out)
    with zipfile.ZipFile(out) as z:
        assert f not in z.namelist()

def test_button_to_replaced_target_is_live():
    e=TWBEditor('')
    e.add_dashboard('Page one')
    board(e,'Page two','Page one')
    board(e,'Page one','Page two')
    for n,other in [('Page one','Page two'),('Page two','Page one')]:
        button=e.root.find(f"dashboards/dashboard[@name='{n}']//button")
        identity=e.root.find(f"windows/window[@class='dashboard'][@name='{other}']/simple-id").get('uuid')
        assert button.get('action')==f'tabdoc:goto-sheet window-id="{identity}"'

@pytest.mark.parametrize('opts',[dict(data_base64='eHh4'),dict(data_base64=None),dict(data_base64=PNG,tooltip_text=3)])
def test_validate_before_replacing(opts):
    e=TWBEditor('')
    e.add_dashboard('Main')
    e.add_dashboard('End')
    old=e.root.find("dashboards/dashboard[@name='Main']")
    with pytest.raises(ValueError):
        board(e,'Main','End',**opts)
    assert old is e.root.find("dashboards/dashboard[@name='Main']")

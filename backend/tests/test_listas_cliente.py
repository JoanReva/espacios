import pytest

from conftest import como


@pytest.mark.parametrize("usuario, abiertos, cerrados", [
    ("u-ruben", [], []),
    ("u-sofia", ["esp-002", "esp-003", "esp-008"], ["esp-006"]),
    ("u-marta", ["esp-001", "esp-004"], ["esp-005"]),
    ("u-carlos", ["esp-003"], ["esp-007"]),
    ("u-elena", ["esp-009"], ["esp-010"]),
])
def test_cliente_lista_solo_sus_invitaciones(client, usuario, abiertos, cerrados):
    for estado, esperados in (("abierto", abiertos), ("cerrado", cerrados)):
        resp = client.get("/api/espacios", params={"estatus": estado}, headers=como(usuario))
        assert resp.status_code == 200
        assert sorted(e["id"] for e in resp.json()) == esperados

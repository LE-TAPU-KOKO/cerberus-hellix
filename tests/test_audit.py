from lab.audit import retention


def test_collision(tmp_path):
    path = tmp_path / "fixture.csv"
    path.write_text("src_ip,dst_ip,src_port,dst_port,full_url\na,b,1,2,/one\na,b,1,2,/two\n")
    result = retention(path)
    assert (result["distinct"], result["multiple"], result["retained"]) == (2, 1, 1)

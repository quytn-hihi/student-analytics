import pytest
from PyQt6.QtCore import QEvent

from app.accounts.rules import User
from app.accounts import queries as account_queries
from app.courses import queries as course_queries
from app.common.database import Database, DatabaseError
from tests.helpers import destroy, wait_until


@pytest.fixture
def user():
    return User(1, "gv01", "Nguyễn Văn A", "a@truong.edu.vn")


@pytest.fixture
def offline_db():
    def no_url():
        raise AssertionError("không được chạm vào cơ sở dữ liệu")

    return Database(no_url)


def test_navigation_switches_pages(qt_app, offline_db, user):
    from app.main_window import MainWindow

    window = MainWindow(offline_db, user)
    assert window.pages.currentWidget() is window.courses_section
    for key, page in (("search", window.search_page), ("account", window.account_page)):
        window.sidebar.buttons[key].click()
        assert window.pages.currentWidget() is page
        assert window.sidebar.buttons[key].isSelected
    window.close()


def test_login_form_reports_empty_fields(qt_app, offline_db):
    from app.accounts.login_window import LoginWindow

    window = LoginWindow(offline_db)
    form = window.login_form
    form.button.click()
    assert not form.button.isEnabled()
    wait_until(qt_app, form.button.isEnabled)
    assert form.fields["username"].error_label.text() == "Nhập tên đăng nhập."
    assert form.fields["password"].error_label.text() == "Nhập mật khẩu."
    window.close()


def test_connection_error_is_shown_not_raised(qt_app, monkeypatch):
    from app.accounts.login_window import LoginWindow

    db = Database(lambda: "")
    monkeypatch.setattr(db, "open", lambda: (_ for _ in ()).throw(DatabaseError("Mất mạng")))
    window = LoginWindow(db)
    window.check_connection()
    wait_until(qt_app, lambda: window.login_form.message.text() == "Mất mạng")
    window.close()


def test_session_flow(qt_app, offline_db, user, monkeypatch):
    """Đăng nhập → sửa thông tin → đăng xuất, và phiên được xóa."""
    from app.controller import AppController
    from app.accounts.login_window import LoginWindow
    from app.main_window import MainWindow

    renamed = User(1, "gv01", "Tên Mới", "a@truong.edu.vn")
    monkeypatch.setattr(offline_db, "open", lambda: None)
    monkeypatch.setattr(account_queries, "login", lambda *a: user)
    monkeypatch.setattr(course_queries, "list_years", lambda *a: [])
    monkeypatch.setattr(account_queries, "update_profile", lambda *a, **k: renamed)

    controller = AppController(offline_db)
    controller.start()
    assert isinstance(controller.window, LoginWindow)

    controller.window.login_form.button.click()
    wait_until(qt_app, lambda: isinstance(controller.window, MainWindow))
    assert controller.user == user

    main_window = controller.window
    main_window.account_page.profile_form.button.click()
    wait_until(qt_app, lambda: controller.user == renamed)

    destroyed = []
    main_window.destroyed.connect(lambda: destroyed.append(True))
    main_window.sidebar.buttons["logout"].click()
    assert controller.user is None
    assert isinstance(controller.window, LoginWindow)
    assert controller.window.login_form.value("password") == ""
    qt_app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert destroyed
    controller.window.close()


@pytest.fixture
def login(qt_app, offline_db):
    from app.accounts.login_window import LoginWindow

    window = LoginWindow(offline_db)
    window.show()
    qt_app.processEvents()
    yield window
    destroy(qt_app, window)


def test_login_window_is_as_large_as_the_main_window(qt_app, offline_db, user):
    from app.accounts.login_window import LoginWindow
    from app.main_window import MainWindow

    # Cả hai đều chưa hiện: khi hiện, khung cửa sổ làm lệch pos()
    login, window = LoginWindow(offline_db), MainWindow(offline_db, user)
    assert login.size() == window.size() and login.minimumSize() == window.minimumSize()
    assert login.pos() == window.pos()
    destroy(qt_app, login)
    destroy(qt_app, window)


def test_message_does_not_resize_login_window(qt_app, login):
    from app.shared_ui.window_size import MIN_HEIGHT

    size = login.size()
    login.login_form.show_message("Tên đăng nhập hoặc mật khẩu không đúng. " * 3)
    qt_app.processEvents()
    assert login.size() == size
    # Windows ép cửa sổ cao ít nhất bằng heightForWidth(); chế độ offscreen không làm vậy.
    assert login.heightForWidth(login.width()) <= MIN_HEIGHT


def test_everything_fits_in_the_smallest_window(qt_app, login):
    """Kể cả khi đăng ký báo lỗi ở mọi ô và thêm một dòng lỗi chung."""
    from app.shared_ui.window_size import MIN_HEIGHT, MIN_WIDTH

    login.resize(MIN_WIDTH, MIN_HEIGHT)
    login.register_tab.click()
    form = login.register_form
    for field in form.fields.values():
        field.set_error("Lỗi")
    form.show_message("Không kết nối được cơ sở dữ liệu. Hãy kiểm tra mạng rồi thử lại.")
    for _ in range(3):
        qt_app.processEvents()
    assert login.height() == MIN_HEIGHT
    bottom = form.button.mapTo(login, form.button.rect().bottomLeft()).y()
    assert bottom < MIN_HEIGHT
    top = login.login_tab.mapTo(login, login.login_tab.rect().topLeft()).y()
    assert top >= login.titleBar.height()


def test_tabs_and_links_switch_forms(qt_app, login):
    def shown():
        return login.current_form, login.login_tab.isChecked(), login.register_tab.isChecked()

    assert shown() == (login.login_form, True, False)
    login.register_tab.click()
    assert shown() == (login.register_form, False, True)
    login.register_form.switch_button.click()
    assert shown() == (login.login_form, True, False)
    login.login_form.switch_button.click()
    assert shown() == (login.register_form, False, True)


def test_heading_stays_put_when_switching(qt_app, login):
    def top():
        qt_app.processEvents()
        return login.login_tab.mapTo(login, login.login_tab.rect().topLeft()).y()

    before = top()
    login.register_tab.click()
    assert top() == before


def test_switching_forms_clears_what_was_typed(qt_app, login):
    login.login_form.set_value("password", "bimat123")
    login.login_tab.click()  # bấm lại tab đang mở thì không mất
    assert login.login_form.value("password") == "bimat123"
    login.register_tab.click()
    login.login_tab.click()
    assert login.login_form.value("password") == ""


def test_main_window_takes_the_place_of_the_login_window(qt_app, offline_db, user, login):
    from app.main_window import MainWindow
    from app.shared_ui.window_size import show_in_place_of

    login.setGeometry(30, 40, 1300, 700)
    window = MainWindow(offline_db, user)
    window.sidebar.panel._request = 1  # không tải dữ liệu
    show_in_place_of(window, login)
    assert window.geometry() == login.geometry()
    destroy(qt_app, window)


def test_main_window_opens_maximized_after_a_maximized_login_window(qt_app, offline_db, user, login):
    from app.main_window import MainWindow
    from app.shared_ui.window_size import show_in_place_of

    if qt_app.platformName() != "windows":
        pytest.skip("qframelesswindow cần cửa sổ Windows thật khi phóng to")
    login.showMaximized()
    window = MainWindow(offline_db, user)
    window.sidebar.panel._request = 1  # không tải dữ liệu
    size = window.size()
    show_in_place_of(window, login)
    assert window.isMaximized()
    window.showNormal()
    qt_app.processEvents()
    assert window.size() == size
    destroy(qt_app, window)

from app.repo import get_repo

if __name__ == '__main__':
    get_repo().init_db()
    print("数据库初始化成功")
from flask import Flask, render_template, request, redirect
from pymysql import connections
import os
import boto3
from config import *

app = Flask(__name__)

bucket = custombucket
region = customregion

db_conn = connections.Connection(
    host=customhost,
    port=3306,
    user=customuser,
    password=custompass,
    db=customdb

)
output = {}
table = 'employee'


@app.route("/", methods=['GET', 'POST'])
def home():
    return render_template('AddEmp.html')


@app.route("/about", methods=['GET'])
def about():
    return redirect("https://www.tarc.edu.my")


@app.route("/getemp", methods=['GET', 'POST'])
def GetEmp():
    return render_template('GetEmp.html')


@app.route("/fetchdata", methods=['POST'])
def FetchData():
    emp_id = request.form['emp_id']
    db_conn.ping(reconnect=True)
    cursor = db_conn.cursor()
    try:
        cursor.execute(
            "SELECT emp_id, first_name, last_name, pri_skill, location FROM employee WHERE emp_id = %s",
            (emp_id,))
        row = cursor.fetchone()
    finally:
        cursor.close()

    if row is None:
        return "No employee found with ID " + str(emp_id)

    image_key = "emp-id-" + str(emp_id) + "_image_file"
    image_url = "https://{0}.s3.amazonaws.com/{1}".format(custombucket, image_key)
    try:
        image_url = boto3.client('s3', region_name=customregion).generate_presigned_url(
            'get_object', Params={'Bucket': custombucket, 'Key': image_key}, ExpiresIn=3600)
    except Exception as e:
        print("presign failed:", e)

    return render_template('GetEmpOutput.html', id=row[0], fname=row[1], lname=row[2],
                           interest=row[3], location=row[4], image_url=image_url)



@app.route("/diag", methods=['GET'])
def diag():
    lines = []
    try:
        db_conn.ping(reconnect=True)
        cur = db_conn.cursor()
        cur.execute("SELECT DATABASE(), CURRENT_USER()")
        lines.append("DB connected: %s" % (cur.fetchone(),))
        cur.execute("SHOW TABLES")
        lines.append("Tables: %s" % (cur.fetchall(),))
        cur.execute("DESCRIBE employee")
        lines.append("employee columns: %s" % (cur.fetchall(),))
        cur.execute("SELECT COUNT(*) FROM employee")
        lines.append("employee row count: %s" % (cur.fetchone(),))
        cur.close()
    except Exception as e:
        lines.append("DB ERROR: %r" % (e,))
    try:
        boto3.resource('s3', region_name=customregion).Bucket(custombucket).put_object(Key="diag-test.txt", Body=b"ok")
        lines.append("S3 write OK to bucket " + custombucket)
    except Exception as e:
        lines.append("S3 ERROR: %r" % (e,))
    return "<pre>" + "\n".join(lines) + "</pre>"

@app.route("/addemp", methods=['POST'])
def AddEmp():
    emp_id = request.form['emp_id']
    first_name = request.form['first_name']
    last_name = request.form['last_name']
    pri_skill = request.form['pri_skill']
    location = request.form['location']
    emp_image_file = request.files['emp_image_file']

    insert_sql = "INSERT INTO employee (emp_id, first_name, last_name, pri_skill, location) VALUES (%s, %s, %s, %s, %s)"

    if emp_image_file.filename == "":
        return "Please select a file"

    db_conn.ping(reconnect=True)
    cursor = db_conn.cursor()

    try:
        try:
            cursor.execute(insert_sql, (emp_id, first_name, last_name, pri_skill, location))
            db_conn.commit()
        except Exception as e:
            return "Database insert failed: " + str(e)
        emp_name = "" + first_name + " " + last_name
        # Uplaod image file in S3 #
        emp_image_file_name_in_s3 = "emp-id-" + str(emp_id) + "_image_file"
        s3 = boto3.resource('s3', region_name=customregion)

        try:
            print("Data inserted in MySQL RDS... uploading image to S3...")
            s3.Bucket(custombucket).put_object(Key=emp_image_file_name_in_s3, Body=emp_image_file)
        except Exception as e:
            return "S3 upload failed: " + str(e)

    finally:
        cursor.close()

    print("all modification done...")
    return render_template('AddEmpOutput.html', name=emp_name)


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=80, debug=True)


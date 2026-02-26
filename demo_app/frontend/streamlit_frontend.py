import streamlit as st
from httpx import Client

# Initialize session state for form data
if 'operation' not in st.session_state:
    st.session_state.operation = None
if 'num1' not in st.session_state:
    st.session_state.num1 = 0.0
if 'num2' not in st.session_state:
    st.session_state.num2 = 0.0

# Function to perform an arithmetic operation
async def calculate(operation, num1, num2):
    client = Client()
    try:
        response = await client.post('http://localhost:5000/calculate', json={'operation': operation, 'num1': num1, 'num2': num2})
        response.raise_for_status()
        result = response.json()
        return result['result']
    except Exception as e:
        st.error(f'Error: {e}')

# Main Streamlit app
st.title('Calculator API Client')
st.write('Perform basic arithmetic operations using the Calculator API.')

operation = st.selectbox('Operation', ['add', 'subtract', 'multiply', 'divide'])
num1 = st.number_input('Number 1', value=0.0)
num2 = st.number_input('Number 2', value=0.0)

if st.button('Calculate'):
    result = calculate(operation, num1, num2)
    if result is not None:
        st.success(f'Result: {result}')
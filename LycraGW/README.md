## Utilisation du code d'Elfrich pour visualisation et acquisition de signaux avec piezo.

### Créer un environnement virtuel 'LycraGW' avec pyenv et l'activer

On crée avec :

$ pyenv virtualenv 3.12 LycraGW

$ pyenv local LycraGW

Le "3.12" est pour la version de python qui sera utilisée dans l'environnement.

Comme on a rajouté : 

eval "$(pyenv virtualenv-init -)"

dans le .bashrc, l'environnement virtuel se déclenche quand on rentre dans le répertoire (en ligne de commande dans un terminal)

Si on ne rajoute pas ça dans le .bashrc, on active l'environnement avec : 

$ pyenv activate LycraGW
 
et on désactive avec 

$ pyenv deactivate

### installation de package

On installe dans l'environnement :

Pyqt5:

$ pip install PyQt5-5.15.11-cp38-abi3-manylinux_2_17_x86_64.whl

pyqtgraph:

$ pip install pyqtgraph

pyserial:

$ pip install pyserial

matplotlib:

$ pip install matplotlib

bitstring:

$ pip install bitstring


### Execution du code

L'interface de visuatlisation/acquisition se lance avec :

$ python main_gui0_II.py
